"""Plain Inkling with its middle blocks run more than three times. Written after the first grades: exploratory."""
import argparse
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np
from tokenizers import Tokenizer
import torch

from common import check, clock, inputs, log, sha, write
from cpu import PIN, guard, mix, rms
from inkling import TOKENIZER, Reader, encode


class Deep(Reader):
    def read(self, ids, passes):
        """The final rows after three passes, four passes and so on. The pinned loop with a longer core."""
        m = self.d
        h = rms(m['model.embed_tokens.weight'][ids].float()) * m['model.embed_tokens.embed_norm.weight']
        states = []
        qm = m['model.message_input.qm_query'].view(12, 2, 2304)
        kv = m['model.message_input.kv_query'].view(12, 2, 2304)
        for i in range(6):
            h = super().block(i, h, states, None)
        anchor = (h, states.copy())
        ends, prev = [], None
        for p in range(passes):
            if p:
                # Every later pass restarts from the stem and reads messages from the pass before it.
                prev = states[len(anchor[1]) + 1:] + [h]
                h, states = anchor[0], anchor[1].copy()
            for i in range(6, 18):
                j = i - 6
                msg = None if prev is None else mix(prev, torch.cat([qm[j, :1], kv[j], qm[j, 1:]]))
                h = super().block(i, h, states, msg)
            check(len(states) == 3 and torch.isfinite(h).all(), 'unexpected depth')
            if p >= 2:
                ends.append(self.coda((*states, h)))
        return ends


@torch.inference_mode()
def execute(args):
    start = clock()
    guard(60)
    check(torch.get_num_threads() == 6 and 3 <= args.passes <= 8, 'worker configuration')
    model_dir = Path(os.environ['MODEL'])
    out = args.output
    out.mkdir(mode=0o700)
    rows = inputs(args.data)
    check(sha(model_dir/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(model_dir/'tokenizer.json'))
    prepared = [encode(tok, r) for r in rows]
    t0 = clock()
    model = Deep(model_dir)
    head = model.d['lm_head.weight']
    ready = clock()
    print('Inkling loaded', PIN, len(rows), 'inputs', flush=True)
    for n, (row, (ids, digest, first)) in enumerate(zip(rows, prepared)):
        begin = clock()
        ends = model.read(ids, args.passes)
        w = head[first].float()
        table = [[float(v) for v in 30 * torch.tanh((w @ x[-1]) / 30)] for x in ends]
        spent = clock() - begin
        if n in (0, len(rows) - 1):
            check(torch.equal(ends[0], model.hidden(ids)), 'three pass parity')
        log(out/'local.jsonl', dict(id=row['id'], tokens=len(ids), prompt_sha=digest, passes=list(range(3, args.passes + 1)),
                                    scores=table, choice=[int(np.argmax(s)) for s in table], ns=spent))
        if n % 5 == 0 or n + 1 == len(rows):
            print('completed', n + 1, len(rows), 'seconds', round((clock() - ready) / 1e9, 2), flush=True)
    end = clock()
    write(out/'receipt.json', dict(
        model=PIN, tokenizer=TOKENIZER, python=sys.version.split()[0], torch=torch.__version__, numpy=np.__version__,
        count=len(rows), passes=args.passes, threads=torch.get_num_threads(), data=sha(args.data),
        choices=sha(out/'local.jsonl'), setup_ns=t0 - start, load_ns=ready - t0, elapsed_ns=end - start,
        peak_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024, cpu_seconds=time.process_time(),
        expert=sha('expert.so')))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('data', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--passes', type=int, required=True, help='most times the middle blocks run')
    execute(p.parse_args())
