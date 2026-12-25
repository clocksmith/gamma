"""The 24 chats of step 1, from what the original wrote in goal 4's round 1. usage: pick_texts.py REQUESTS.jsonl ROUND1/stock OUT.jsonl   Prints counts only.

Only chats that ended by themselves and whose thought has at most LONGEST tokens, in an order given by a hash. Longer ones would double the time.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

COUNT, LONGEST = 24, 400


def main(requests, stock, out):
    rows = lambda p: {r['id']: r for r in map(json.loads, p.read_text().splitlines())}
    asked, said, thought = rows(requests), rows(stock/'answers.jsonl'), rows(stock/'private.jsonl')
    fit = [i for i, r in said.items() if r['ended'] and r['think']['closed'] and 0 < r['think']['tokens'] <= LONGEST]
    fit.sort(key=lambda i: sha256(f'compact texts|{i}'.encode()).hexdigest())
    chosen = [dict(id=i, messages=asked[i]['messages'], thought=thought[i]['text'], answer=said[i]['answer']) for i in fit[:COUNT]]
    if len(chosen) != COUNT:
        raise SystemExit('too few')
    with out.open('x') as f:
        f.writelines(json.dumps(x, ensure_ascii=False) + '\n' for x in chosen)
    print(COUNT, 'of', len(fit), 'that fit, of', len(said), '| tokens written', sum(said[x['id']]['think']['tokens'] + said[x['id']]['answer_tokens'] for x in chosen), '|', sha256(out.read_bytes()).hexdigest())


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
