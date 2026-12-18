"""Reconstruct choices, compare against the independent scorer and summarize diagnostics."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

from common import check, sha, write, order
from policy import ARMS, READS, gate, read_rows, choose, train, decide, join


def counts(a, b):
    return dict(wins=sum(x > y for x, y in zip(a, b, strict=True)),
                losses=sum(x < y for x, y in zip(a, b, strict=True)),
                ties=sum(x == y for x, y in zip(a, b, strict=True)))


def impact(correct, base, jobs):
    changes = Counter()
    for j, x, y in zip(jobs, correct, base, strict=True):
        changes[j] += x-y
    net = sum(changes.values())
    drops = [net - d for d in changes.values()]
    return dict(**counts(correct, base), net=net, jobs_up=sum(x > 0 for x in changes.values()),
                jobs_down=sum(x < 0 for x in changes.values()), leave_one_out=[min(drops), max(drops)])


def score(records, key, width):
    """Accept complete decisions only, in request order. Never refit a reader here."""
    check(len(records) == width*12 == len(key) and set(key.values()) == {'Yes', 'No'}, 'coverage')
    jobs = [r['id'][:3] for r in records]
    check(len(set(jobs)) == width and set(Counter(jobs).values()) == {12}, 'jobs')
    local, peer, calibrated = ([int(r[k] == (key[r['id']] == 'Yes')) for r in records]
                               for k in ('local', 'peer', 'calibrated'))
    answers = {'local': local, 'calibrated': calibrated, 'Qwen': peer}
    summary = dict(requests=len(key), jobs=width, local=dict(correct=sum(local)),
                   calibrated=dict(correct=sum(calibrated)),
                   peer=dict(correct=sum(peer), repairs=counts(peer, local)['wins'],
                             regressions=counts(peer, local)['losses']), methods={})
    cohorts = {}
    for m in ARMS:
        ids = [i for i, r in enumerate(records) if r['selected'][m]]
        check(len(ids) == len(records)//4, 'call count')
        cohorts[m] = ids
        for mode in ('always', 'gated'):
            a = local.copy()
            for i in ids:
                if mode == 'always' or records[i]['adopt'][m]:
                    a[i] = peer[i]
            answers[m+'-'+mode] = a

    def against(a):
        wins = counts(a, local)
        by_job = {job: sum(a[i]-local[i] for i, j in enumerate(jobs) if j == job)
                  for job in sorted(set(jobs))}
        return dict(correct=sum(a), repairs=wins['wins'], losses=wins['losses'],
                    net=sum(a)-sum(local), by_job=by_job,
                    paired={r: counts(a, answers[r]) for r in ('A-always', 'F0-gated')})

    same, skipped = {}, {}
    for m, ids in cohorts.items():
        before = against(answers[m+'-always'])
        summary['methods'][m] = dict(calls=len(ids), local_errors_touched=sum(1-local[i] for i in ids),
            possible_repairs=before['repairs'], possible_losses=before['losses'],
            declined=sum(1-records[i]['adopt'][m] for i in ids),
            always=before, gated=against(answers[m+'-gated']))
    for k in READS:
        m = 'F'+k
        shared, optional = local.copy(), local.copy()
        declines = 0
        for i in cohorts['A']:
            if records[i]['common'][k]:
                shared[i] = peer[i]
            else:
                declines += 1
        same[m] = dict(calls=len(cohorts['A']), declined=declines, **against(shared))
        called = [i for i in cohorts[m] if records[i]['scores'][m] > 0]
        for i in called:
            if records[i]['adopt'][m]:
                optional[i] = peer[i]
        skipped[m] = dict(calls=len(called), declined=sum(1-records[i]['adopt'][m] for i in called),
                          **against(optional))
    primary = answers['FC-gated']
    rivals = ('local', 'calibrated', 'A-always', 'A-gated', 'F0-gated')
    effects = {k: impact(primary, answers[k], jobs) for k in rivals}
    screen = all(e['net'] >= 4 and e['leave_one_out'][0] > 0 for e in effects.values())
    # Identify batches where useful replies collide under the fixed cap, in hindsight only.
    eligible = [sum(x > y for x, y in zip(peer[i:i+width], local[i:i+width], strict=True))
                for i in range(0, len(records), width)]
    return dict(summary=summary, common_calls=same, positive_only=skipped, comparisons=effects,
                screen=screen, eligible_by_round=eligible,
                cap_ceiling=sum(local)+sum(min(width//4, n) for n in eligible))


def fidelity(rows, key):
    """Decoding and correctness are different endpoints."""
    result = {}
    for k in READS[1:]:
        result[k] = []
        for p in range(3):
            g = [r[k][p] for r in rows]
            result[k].append(dict(
                same=sum((v > 0) == (r['gap'] > 0) for v, r in zip(g, rows, strict=True)),
                mae=sum(abs(v-r['gap']) for v, r in zip(g, rows, strict=True))/len(rows),
                correct=sum((v > 0) == (key[r['id']] == 'Yes') for v, r in zip(g, rows, strict=True))))
    return result


def evaluate(where, stage):
    seq = order()
    bound = json.loads((Path(__file__).parent/'CASES.json').read_text())
    for f in ('teach.json',) if stage == 'teach' else ('teach.json', 'test.json'):
        check(sha(where/f) == bound[f], f)
    teaching = json.loads((where/'teach.json').read_bytes())
    prompts = seq['lens'] + seq['learn']
    rows = read_rows(where/'teach/local/local.jsonl', prompts)
    peer = read_rows(where/'teach/peer/calls.jsonl', prompts)
    n = len(seq['lens'])
    model = train(rows, peer, teaching, n)
    check(model == json.loads((where/'model.json').read_bytes()), 'training drift')
    if stage == 'teach':
        rows, peer = rows[n:], peer[n:]
        key = {r['id']: teaching[r['id']] for r in rows}
        width = 12
    else:
        rows = read_rows(where/'test/local/local.jsonl', seq['test'])
        peer = read_rows(where/'test/peer/calls.jsonl', seq['test'])
        key = json.loads((where/'test.json').read_bytes())
        width = 20
    requested = choose(rows, model, width)
    lookup = {r['id']: r for r in peer}
    results = join(decide(requested, model, lookup.__getitem__), peer)
    report = score(results, key, width)
    report['readouts'] = fidelity(rows, key)
    if stage == 'test':
        check(requested == json.loads((where/'choices.json').read_bytes()), 'proposal drift')
        check(results == json.loads((where/'decisions.json').read_bytes()), 'adoption drift')
        scorer = Path(__file__).parent/'independent.py'
        ref = json.loads(subprocess.check_output([sys.executable, '-I', '-B', scorer,
                                                 where/'test.json', where/'decisions.json']))
        check(report['summary'] == ref, 'independent recount differs')
    return report


if __name__ == '__main__':
    root, phase, destination = sys.argv[1:]
    check(phase in ('teach', 'test'), 'bad phase')
    report = evaluate(Path(root), phase)
    write(destination, report)
    raw = report['summary']
    print('items', raw['requests'], 'local', raw['local'], 'calibration', raw['calibrated'],
          'peer', raw['peer'], 'ceiling', report['cap_ceiling'])
    for name, r in raw['methods'].items():
        print(name, 'errors', r['local_errors_touched'], 'offered', r['possible_repairs'],
              r['possible_losses'], 'always', r['always']['correct'], 'gated', r['gated']['correct'],
              'declined', r['declined'])
    print('primary comparisons', report['comparisons'])
