"""Generate a network-free inspection page from completely verified public records."""
import argparse
import json
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parent))
from common import check, compact, inputs, sha
from ledger import validate, nanos, load
from policy import ARMS, choose, gate, decide, join
from score import evaluate


def pack(root, phase):
    training = phase == 'teach'
    expected = load(root, 'teaching.json' if training else 'report.json')
    check(expected == evaluate(root, phase), 'recount')
    items = inputs(root/(phase+'.jsonl'), phase)
    original, peer, _, _, _ = validate(root, phase)
    if training:
        original, peer, items = original[96:], peer[96:], items[96:]
    width = 12 if training else 20
    key = load(root, phase+'.json')
    model = load(root, 'model.json')
    plans = choose(original, model, width)
    lookup = {p['id']: p for p in peer}
    rows = join(decide(plans, model, lookup.__getitem__), peer)
    packed = []
    for i, (row, q, helper) in enumerate(zip(rows, items, peer, strict=True)):
        check(row['id'] == q['id'] == helper['id'], 'request')
        start = i-i % width
        batch = rows[start:start+width]
        ranks = {}
        for m in ARMS:
            ranks[m] = 1+sorted(batch, key=lambda r: (-r['scores'][m], r['id'])).index(row)
            check((ranks[m] <= width//4) == row['selected'][m], 'priority')
        packed.append(dict(**q, truth=int(key[q['id']] == 'Yes'), local=row['local'], peer=row['peer'],
                           selected=row['selected'], adopt=row['adopt'], round=i//width+1, rank=ranks,
                           ms=helper['wall_ns']/1e6, tokens=helper['tokens'], bytes=helper['bytes']))
    summary = expected['summary']
    for m, result in summary['methods'].items():
        for mode in ('always', 'gated'):
            answers = [r['peer'] if r['selected'][m] and (mode == 'always' or r['adopt'][m])
                       else r['local'] for r in packed]
            check(sum(x == r['truth'] for x, r in zip(answers, packed, strict=True)) ==
                  result[mode]['correct'], 'vote count')
    return dict(rows=packed, sample='Training only' if training else '20 evaluation jobs',
                width=width, local=summary['local']['correct'], peer=summary['peer']['correct'],
                baseMs=sum(r['ns']['render']+r['ns']['original'] for r in original)/1e6,
                branchMs={m: sum(nanos(r, gate(m)) for r in original)/1e6 for m in ARMS})


def build(data, path):
    raw = compact(data).replace('<', '\\u003c')
    js = (BASE/'page.js').read_text()
    check('</script' not in js and json.loads(raw) == data, 'encoding')
    fragment = (BASE/'panel.template').read_text().replace('___SCRIPT___', js).replace('___DATA___', raw)
    wrapper = (BASE/'offline.template').read_text()
    check(wrapper.count('___PANEL___') == 1, 'page')
    with path.open('x', encoding='utf-8') as output:
        output.write(wrapper.replace('___PANEL___', fragment))
    print(path.name, path.stat().st_size, sha(path))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('output', type=Path)
    p.add_argument('--teaching', action='store_true')
    args = p.parse_args()
    build(pack(BASE.parent/'evidence', 'teach' if args.teaching else 'test'), args.output)
