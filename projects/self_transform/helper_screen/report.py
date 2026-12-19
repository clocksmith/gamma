"""Grade both sets from the recorded outputs, apply the decision rule and total the costs."""
import json
from math import sqrt
from pathlib import Path
import sys

from score import decide, grade, load, votes


def part(rows, prefix):
    return [r for r in rows if r['id'].startswith(prefix)]


def clustered(arm, base):
    """The lead in standard errors when jobs, not items, are the independent units."""
    jobs = sorted({i.split('-')[0] for i in base})
    per = [sum(arm[i] - base[i] for i in base if i.split('-')[0] == j) for j in jobs]
    mean = sum(per) / len(per)
    spread = sqrt(len(per) / (len(per) - 1) * sum((d - mean) ** 2 for d in per))
    return round(sum(per) / spread, 3) if spread else 0.0


def by_job(marks):
    """Correct answers per job for each arm. Twelve items a job show headroom and decide nothing."""
    names = sorted({i.split('-')[0] for i in marks['inkling-3']})
    return {j: {arm: sum(v for i, v in m.items() if i.split('-')[0] == j) for arm, m in marks.items()} for j in names}


def jobs(evidence, arms):
    run = evidence/'run'
    inkling = load(run/'inkling/local.jsonl')
    helpers = {a: load(run/a/'calls.jsonl') for a in arms}
    out = {}
    for name in 'ab':
        requests = load(evidence/name/'requests.jsonl')
        key = json.loads((evidence/name/'key.json').read_text())
        out.update(by_job(votes(requests, key, part(inkling, name), {a: part(c, name) for a, c in helpers.items()})))
    return out


def helper_cost(calls, receipt):
    # A helper records its thread count in the server arguments. An Inkling thinking arm records it directly.
    thoughts = [c['think'] for c in calls if c['think']]
    threads = receipt['threads'] if 'threads' in receipt else int(receipt['argv'][receipt['argv'].index('-t') + 1])
    return dict(requests=len(calls), seconds=round(sum(c['wall_ns'] for c in calls) / 1e9, 2),
                prompt_tokens=sum(c['tokens'] for c in calls),
                thinking_tokens=sum(t['tokens'] for t in thoughts),
                thoughts_started=sum(t.get('started', True) for t in thoughts),
                thoughts_closed=sum(t['closed'] for t in thoughts),
                peak_bytes=receipt['peak_bytes'], threads=threads)


def report(evidence, arms):
    run = evidence/'run'
    inkling = load(run/'inkling/local.jsonl')
    helpers = {a: load(run/a/'calls.jsonl') for a in arms}
    out = {}
    for name in 'ab':
        requests = load(evidence/name/'requests.jsonl')
        key = json.loads((evidence/name/'key.json').read_text())
        mine = {a: part(c, name) for a, c in helpers.items()}
        out[name] = grade(requests, key, part(inkling, name), mine)
        correct = votes(requests, key, part(inkling, name), mine)
        for arm, record in out[name]['arms'].items():
            record['job_errors'] = clustered(correct[arm], correct['inkling-3'])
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
    make, arms = (jobs, sys.argv[3:]) if sys.argv[2:3] == ['--jobs'] else (report, sys.argv[2:])
    print(json.dumps(make(folder, arms), indent=1, sort_keys=True))
