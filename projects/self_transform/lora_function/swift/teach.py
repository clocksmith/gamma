"""Does the adapter think less and stay right? Same 240 requests, settings and code path as the stock run in ../../brief."""
import argparse
import json
import os
from pathlib import Path
import resource
import time

from tokenizers import Tokenizer
import torch

import adapter
from brief import prepare
import cpu
from common import check, clock, inputs, log, sha, write
from inkling import TOKENIZER
from passes import Folded, qualify
import think

LEVEL, CAP = '0.2', 400


def replay(model, tok, prepared, special, out, locked):
    """Stock must reproduce the locked stock run's first batch, thought for thought, or the comparison is off."""
    out.mkdir(mode=0o700)
    think.serve(model, tok, prepared[:think.LANES], CAP, special, out)
    got = [json.loads(x) for x in (out/'calls.jsonl').read_text().splitlines()]
    want = {r['id']: r for r in map(json.loads, locked.read_text().splitlines())}
    same = [r['think']['sha'] == want[r['id']]['think']['sha'] and r['choice'] == want[r['id']]['choice']
            and r['prompt_sha'] == want[r['id']]['prompt_sha'] for r in got]
    check(len(same) == think.LANES and all(same), f'stock replay {sum(same)} of {len(same)}')


@torch.inference_mode()
def execute(args):
    cpu.guard(60)
    check(torch.get_num_threads() == 6, 'worker configuration')
    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT)]
    check(all(x is not None for x in special), 'special tokens')
    rows = inputs(args.data)
    prepared = prepare(tok, rows, 'full')
    adapters = {rank: adapter.load(args.adapters/f'r{rank}', rank) for rank in args.ranks}
    args.output.mkdir(mode=0o700)
    model = Folded(root)
    print('Inkling loaded', cpu.PIN, len(rows), 'inputs', flush=True)
    stock = [dict(x) for x in model.layers]
    parity = {'stock': qualify(model, tok, rows)}
    replay(model, tok, prepared, special, args.output/'stock-first', args.locked)
    print('stock replay exact', parity['stock'], flush=True)
    for rank, pairs in adapters.items():
        arm = f'r{rank}'
        out = args.output/arm
        out.mkdir(mode=0o700)
        with adapter.Installed(model.layers, pairs):
            parity[arm] = qualify(model, tok, rows)
            begin = clock()
            for n in range(0, len(prepared), think.LANES):
                record = think.serve(model, tok, prepared[n:n + think.LANES], CAP, special, out)
                log(out/'batches.jsonl', record)
                print(arm, 'completed', min(n + think.LANES, len(rows)), len(rows), 'seconds',
                      round((clock() - begin) / 1e9, 2), 'steps', record['steps'], flush=True)
        undone = all(x[k] is stock[i][k] for i, x in enumerate(model.layers) for k in x)
        check(undone, 'undo ' + arm)
        write(out/'receipt.json', dict(
            model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, arm=arm, level=LEVEL, cap=CAP, count=len(rows),
            adapter=sha(args.adapters/arm/'adapter_model.safetensors'), data=sha(args.data), choices=sha(out/'calls.jsonl'),
            worker=sha(__file__), installer=sha(adapter.__file__), lanes=think.LANES, threads=6, parity=parity[arm], undone=undone,
            serve_ns=clock() - begin, peak_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            cpu_seconds=time.process_time()))
    replay(model, tok, prepared, special, args.output/'stock-last', args.locked)
    print('stock replay after removal exact', flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('data', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--adapters', type=Path, required=True, help='folder holding r32/ and r4/')
    p.add_argument('--ranks', type=int, nargs='+', default=[32, 4])
    p.add_argument('--locked', type=Path, required=True, help="the stock run's calls.jsonl")
    execute(p.parse_args())
