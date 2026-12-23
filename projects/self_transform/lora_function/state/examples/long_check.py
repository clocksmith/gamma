"""Prompts with examples run past 1,024 positions, where no earlier bin run read a whole prompt at once. Two of them, of different
lengths and in one batch, are read with the cache, their last 40 tokens one at a time, and must match a read without it. Both are
past 1,024 before the first of those tokens, so every step also leaves out the positions that most layers no longer see.

usage: long_check.py OUT.json REQUESTS.jsonl REQUESTS.jsonl
"""
import json
import os
from pathlib import Path
import sys

import bins as b
import long
from tokenizers import Tokenizer

LAST = 40


@b.torch.inference_mode()
def execute(out, paths):
    b.check(b.torch.get_num_threads() == 6 and not Path(out).exists(), 'worker configuration')
    root = Path(os.environ['MODEL'])
    b.check(b.sha(root/'tokenizer.json') == b.TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    rows = [json.loads(Path(p).read_text().splitlines()[0]) for p in paths]
    asked = [b.prompt(tok, r, 'stock-0.1', 3072, 64) for r in rows]
    b.check(len({len(x) for x in asked}) == len(asked) and min(map(len, asked)) > long.EXTENT + LAST, 'prompt lengths')
    b.cpu.guard(60)
    model = b.passes.Folded(root)
    want = []
    for ids in asked:
        b.think.HISTORY[0] = long.Plain()
        try:
            want.append(model.hidden(ids)[-LAST - 1:])
        finally:
            b.think.HISTORY[0] = b.think.Plain
    cache = long.Long(len(asked), max(map(len, asked)) + 1)
    got = []
    for j, ids in enumerate(asked):
        cache.prefill(j, len(ids) - LAST)
        got.append([model.read(ids[:-LAST], cache)[-1:]])
    for n in range(LAST, 0, -1):
        cache.step(list(range(len(asked))))
        h = model.read([ids[-n] for ids in asked], cache)
        for j in range(len(asked)):
            got[j].append(h[j:j + 1])
    got = [b.torch.cat(x) for x in got]
    gap = max(float((g - w).abs().max()) for g, w in zip(got, want))
    same = all(model.top(g) == model.top(w) for g, w in zip(got, want))
    b.write(Path(out), dict(model=b.cpu.PIN, prompt_tokens=[len(x) for x in asked], data=[b.sha(Path(p)) for p in paths], positions=LAST + 1, gap=gap,
                            same_tokens=same, holds=gap < 1e-2 and same, worker=b.sha(__file__), decoder=b.sha(b.generate.__file__), long=b.sha(long.__file__)))
    print('gap', gap, 'same tokens', same, flush=True)
    b.check(gap < 1e-2 and same, 'long prompts')


if __name__ == '__main__':
    execute(sys.argv[1], sys.argv[2:])
