"""Run a new prefill per distinct retained context. No answer key is available."""
from hashlib import sha256
import os
from pathlib import Path
import resource
import sys
import time

import torch
from tokenizers import Tokenizer

from context import get, message, requests
from common import check, clock, log, sha, write
from wide import Model, PIN, guard

TOKENIZER = 'b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'


@torch.inference_mode()
def run(phase):
    start = clock()
    guard(60)
    check(__debug__ and torch.get_num_threads() == 6, 'worker configuration')
    check(phase in ('teaching', 'evaluation'), 'unknown phase')
    folder = Path(phase)
    result = folder/'out'
    result.mkdir(mode=0o700)
    feedback = get(folder/'support.json')
    if phase == 'evaluation':
        from lessons import decide
        check(decide(feedback, get(folder/'strategy.json')) == get(folder/'policy.json'),
              'policy drift before seeing requests')
    future = get(folder/'requests.json')
    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    check(tok.encode(' Yes', add_special_tokens=False).ids == [155156] and
          tok.encode(' No', add_special_tokens=False).ids == [150166], 'vote tokens')

    def encode(prompt):
        ids = tok.encode(prompt, add_special_tokens=False).ids
        check(0 < len(ids) <= 512 and tok.decode(ids, skip_special_tokens=False) == prompt, 'context')
        return ids

    sizes = [len(encode(prompt)) for _, prompt, *_ in requests(phase, feedback, future)]
    print('checked requests', len(sizes), 'max tokens', max(sizes), flush=True)
    before = clock()
    model = Model(root)
    output = model.d['lm_head.weight'][[155156, 150166]].float()
    loaded = clock()

    def predict(ids):
        h = model.hidden(ids)
        logits = 30 * torch.tanh((output @ h[-1]) / 30)
        check(torch.isfinite(logits).all(), 'nonfinite output')
        return float(logits[0] - logits[1])

    def plain(row):
        begin = clock()
        prompt = message(row, [])
        ids = encode(prompt)
        return dict(id=row['id'], tokens=len(ids), prompt_sha=sha256(prompt.encode()).hexdigest(),
                    gap=predict(ids), elapsed_ns=clock()-begin)

    # Before and after the demonstration panel, request the same two plain items.
    controls = (future[0], future[-1])
    original = list(map(plain, controls))
    ready = clock()
    work = result/'probes.jsonl'
    for i, (_, prompt, detail, routing, rendering) in enumerate(requests(phase, feedback, future)):
        t = clock()
        ids = encode(prompt)
        entered = clock()
        gap = predict(ids)
        done = clock()
        log(work, dict(**detail, gap=gap, tokens=len(ids), select_ns=routing, render_ns=rendering,
                       encode_ns=entered-t, forward_ns=done-entered))
        if i % 5 == 0 or i+1 == len(sizes):
            print('completed', i+1, len(sizes), 'seconds', round((done-ready)/1e9, 2), flush=True)
    finish = clock()
    repeated = list(map(plain, controls))
    for a, b in zip(original, repeated, strict=True):
        check(a['gap'] == b['gap'], 'plain answer changed')
    check(len(sizes) == i+1, 'coverage')
    write(result/'receipt.json', dict(phase=phase, rows=len(sizes), tokens=sum(sizes),
          max_tokens=max(sizes), setup_ns=before-start, load_ns=loaded-before,
          serving_ns=finish-ready, elapsed_ns=clock()-start, cpu_seconds=time.process_time(),
          peak_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
          original=original, repeated=repeated, support=sha(folder/'support.json'),
          requests=sha(folder/'requests.json'), probes=sha(work), model=PIN, expert=sha('expert.so'),
          reader=sha('wide.py'), tokenizer=TOKENIZER, torch=torch.__version__, python=sys.version.split()[0]))


if __name__ == '__main__':
    run(sys.argv[1])
