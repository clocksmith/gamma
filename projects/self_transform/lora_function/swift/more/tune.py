"""Set the two one-number rivals so each spends what rank 4 spent on the old 240 questions. Uses lengths only, never the answers.

usage: tune.py REQUESTS STOCK_FOLDER R4_CALLS OUT
"""
import json
import os
from pathlib import Path
import sys

from tokenizers import Tokenizer
import torch

from brief import prepare
import cpu
from common import check, clock, inputs, sha, write
from inkling import TOKENIZER
from passes import Folded
import simple
import think


@torch.inference_mode()
def main(data, stock, r4, out):
    cpu.guard(60)
    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT)]
    prepared = prepare(tok, inputs(data), 'full')
    calls = {r['id']: r for r in map(json.loads, (stock/'calls.jsonl').read_text().splitlines())}
    texts = {r['id']: r['text'] for r in map(json.loads, (stock/'private.jsonl').read_text().splitlines())}
    model, gaps, skipped, begin = Folded(root), {}, [], clock()
    for n, row in enumerate(prepared, 1):
        ids = tok.encode(texts[row['id']], add_special_tokens=False).ids
        if simple.digest(ids) != calls[row['id']]['think']['sha']:
            skipped.append(row['id'])  # the saved text does not give back the same tokens
            continue
        seen = simple.margins(model, row['start'], special, ids)
        closed = calls[row['id']]['think']['closed']
        check(all(g > 0 for g in seen[:-1]) and (seen[-1] < 0 or not closed), 'stock thought not reproduced ' + row['id'])
        gaps[row['id']] = seen if closed else seen[:-1]
        if n % 24 == 0:
            print(n, len(skipped), 'skipped', round((clock() - begin) / 1e9, 1), flush=True)
    rows = [r for r in prepared if r['id'] in gaps]
    spent = {r['id']: r['steps'] for r in map(json.loads, r4.read_text().splitlines())}
    target = sum(spent[r['id']] for r in rows)
    check(all(simple.steps(calls[r['id']]['think']['tokens'], r) == calls[r['id']]['steps'] for r in rows), 'step count')

    def total(length):
        return sum(simple.steps(length(r['id']), r) for r in rows)

    lengths = {i: calls[i]['think']['tokens'] for i in gaps}
    caps = {c: total(lambda i, c=c: min(lengths[i], c)) for c in range(40, 401)}
    pushes = {b / 20: total(lambda i, b=b: min(lengths[i], simple.pushed(gaps[i], b / 20))) for b in range(0, 401)}
    cap = min(caps, key=lambda c: (abs(caps[c] - target), c))
    push = min(pushes, key=lambda b: (abs(pushes[b] - target), b))
    write(out, dict(questions=len(rows), skipped=skipped, stock=sum(calls[r['id']]['steps'] for r in rows), r4=target,
                    cap=cap, cap_steps=caps[cap], push=push, push_steps=pushes[push],
                    caps={str(c): caps[c] for c in range(40, 401, 20)}, pushes={str(b): pushes[b] for b in list(pushes)[::10]},
                    stock_calls=sha(stock/'calls.jsonl'), r4_calls=sha(r4), seconds=round((clock() - begin) / 1e9, 1)))


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
