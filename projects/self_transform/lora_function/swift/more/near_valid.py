"""Whether the nearby run pairs with stock1, checked apart from and before its grade. usage: near_valid.py STOCK_RUN SWIFT_RUN

For each arm: the two receipts agree on the 14 inputs; stock has no adapter or mask, and rank 4 has its pinned file and mask 111;
each answers hash matches its own file; the rows come in the same order with the same prompt hash, prompt length and thought room.
checks.json holds stock's check and, for rank 4, the adapter's, each with no three-pass difference. Serving time, peak memory and
CPU seconds differ by nature and are printed apart. Exits 1 if the run does not count.
"""
import hashlib
import json
from pathlib import Path
import sys

INPUTS = ('model', 'tokenizer', 'torch', 'arm', 'level', 'window', 'answer_cap', 'count', 'data', 'worker', 'decoder', 'switch',
          'threads', 'lanes')
ADAPTER = '614dac4ac582a609256f3fe5300972b0de70b12bf4f277d2f60cfa13127cc845'
ROW = ('id', 'prompt_sha', 'prompt_tokens')


def rows(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines()]


def check(stock, swift):
    stock, swift, found, ok = Path(stock), Path(swift), {}, True
    for arm in ('near', 'near-think'):
        a, b = stock/arm, swift/(arm + '-111')
        ra, rb = (json.loads((d/'receipt.json').read_text()) for d in (a, b))
        xa, xb = rows(a/'answers.jsonl'), rows(b/'answers.jsonl')
        part = dict(
            differ=[k for k in INPUTS if ra[k] != rb[k]],
            adapters=(ra['adapter'], ra['mask'], rb['adapter'], rb['mask']) == (None, None, ADAPTER, '111'),
            hashes=all(r['answers'] == hashlib.sha256((d/'answers.jsonl').read_bytes()).hexdigest() for r, d in ((ra, a), (rb, b))),
            rows=len(xa) == len(xb) == ra['count'] and all(
                all(p[k] == q[k] for k in ROW) and p['think']['room'] == q['think']['room'] for p, q in zip(xa, xb)),
            cost={k: (ra[k], rb[k]) for k in ('serve_ns', 'peak_bytes', 'cpu_seconds')})
        found[arm] = part
        ok = ok and not part['differ'] and part['adapters'] and part['hashes'] and part['rows']
    ca, cb = (json.loads((d/'checks.json').read_text()) for d in (stock, swift))
    parity = set(ca) == {'stock'} and set(cb) == {'stock', 'adapter'} and all(
        c['three_pass'] == 0.0 for c in (ca['stock'], cb['stock'], cb['adapter']))
    found['checks'] = dict(stock=ca, swift=cb, parity=parity)
    return ok and parity, found


if __name__ == '__main__':
    ok, found = check(*sys.argv[1:])
    print(json.dumps(dict(counts=ok, **found), indent=1))
    sys.exit(0 if ok else 1)
