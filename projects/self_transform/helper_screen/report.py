"""Grade both sets from the recorded outputs, apply the decision rule and total the costs."""
import json
from pathlib import Path
import sys

from score import decide, grade, load


def part(rows, prefix):
    return [r for r in rows if r['id'].startswith(prefix)]


def helper_cost(calls, receipt):
    thoughts = [c['think'] for c in calls if c['think']]
    return dict(requests=len(calls), seconds=round(sum(c['wall_ns'] for c in calls) / 1e9, 2),
                prompt_tokens=sum(c['tokens'] for c in calls),
                thinking_tokens=sum(t['tokens'] for t in thoughts),
                thoughts_closed=sum(t['closed'] for t in thoughts),
                peak_bytes=receipt['peak_bytes'], threads=int(receipt['argv'][receipt['argv'].index('-t') + 1]))


def report(evidence, arms):
    run = evidence/'run'
    inkling = load(run/'inkling/local.jsonl')
    helpers = {a: load(run/a/'calls.jsonl') for a in arms}
    out = {}
    for name in 'ab':
        requests = load(evidence/name/'requests.jsonl')
        key = json.loads((evidence/name/'key.json').read_text())
        out[name] = grade(requests, key, part(inkling, name), {a: part(c, name) for a, c in helpers.items()})
    out['decision'] = decide(out['a'], out['b'])
    receipt = json.loads((run/'inkling/receipt.json').read_text())
    out['costs'] = dict(inkling=dict(
        requests=len(inkling), three_passes_seconds=round(sum(x['ns']['original'] for x in inkling) / 1e9, 2),
        early_reads_seconds=round(sum(sum(x['ns']['passes']) for x in inkling) / 1e9, 2),
        prompt_tokens=sum(x['tokens'] for x in inkling), peak_bytes=receipt['peak_bytes'], threads=6,
        top_token_in_options=sum(x['top_in_set'] for x in inkling)))
    for a, calls in helpers.items():
        out['costs'][a] = helper_cost(calls, json.loads((run/a/'receipt.json').read_text()))
    return out


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    print(json.dumps(report(folder, sys.argv[2:]), indent=1, sort_keys=True))
