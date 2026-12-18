"""Learn on A, measure on B, refit, and lock job choices on C before inference."""
from collections import Counter
import json
import math
from pathlib import Path
import subprocess
import sys

from lessons import by_job, series, options, routes, fit_strategies, decide
from context import get, requests
from common import check, clock, order, sha, write
from policy import apply, expectation

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parent/'readouts/evidence'


def panels(root, phase):
    folder = root/phase
    support = get(folder/'support.json')
    upcoming = get(folder/'requests.json')
    data = folder/'out/probes.jsonl'
    receipt = get(folder/'out/receipt.json')
    ledger = get(folder/'out/ledger.json')
    check(sha(data) == receipt['probes'] and receipt['phase'] == phase, 'probe digest')
    check(receipt['support'] == sha(folder/'support.json') and
          receipt['requests'] == sha(folder/'requests.json'), 'input binding')
    check(ledger['worker'] == sha(HERE/'WORKER.sha256') and
          ledger['data'] == sha(folder/'INPUTS.sha256') and
          ledger['receipt'] == sha(folder/'out/receipt.json'), 'worker binding')
    scope = 'teach' if phase == 'teaching' else 'test'
    check(ledger['verified'] == sha(ORIGINAL/scope/'verified.json'), 'checkpoint')
    native = get(ORIGINAL/scope/'local/receipt.json')
    for k in ('expert', 'tokenizer', 'model', 'torch'):
        check(native[k] == receipt[k], k)
    check(receipt['reader'] == '4bcd182953fa3f1f45121875f6881a2df20f399eb106c3ee575c48646da468b4', 'reader')
    base = {r['id']: r for r in map(json.loads, (ORIGINAL/scope/'local/local.jsonl').read_text().splitlines())}
    for field in ('original', 'repeated'):
        items = receipt[field]
        check([r['id'] for r in items] == [upcoming[0]['id'], upcoming[-1]['id']], 'parity inputs')
        for row in items:
            for key in ('gap', 'prompt_sha', 'tokens'):
                check(row[key] == base[row['id']][key], 'original parity')
    observed = {}
    source = map(json.loads, data.read_text().splitlines())
    for row, (_, _, meta, _, _) in zip(source, requests(phase, support, upcoming), strict=True):
        check(row['lessons'] == list(meta.pop('lessons')), 'lesson order')
        check(all(row[k] == v for k, v in meta.items()), 'probe inputs')
        check(math.isfinite(row['gap']) and row['forward_ns'] > 0 and 0 < row['tokens'] <= 512, 'probe')
        key = row['id'], tuple(row['lessons'])
        check(key not in observed, 'duplicate probe')
        observed[key] = row
    check(len(observed) == receipt['rows'] and
          sum(r['tokens'] for r in observed.values()) == receipt['tokens'], 'coverage')
    return support, upcoming, observed, base


def target_counts(group, feedback, future, records, labels):
    counts = {}
    for j in group:
        paths, _ = options(feedback[j])
        counts[j] = {}
        for m, lesson in paths.items():
            counts[j][m] = sum((records[r['id'], (lesson,)]['gap'] > 0) == (labels[r['id']] == 'Yes')
                               for r in future if r['id'][:3] == j)
    return counts


def learn(root, record=None):
    feedback, future, records, _ = panels(root, 'teaching')
    key = get(ORIGINAL/'teach.json')
    a, b = (by_job(order()[k]) for k in ('lens', 'learn'))
    counts = target_counts(a, feedback, future, records, key)
    start = clock()
    model = fit_strategies(feedback, counts, ('A',))
    locked = decide({j: feedback[j] for j in b}, model)
    fit_a = clock()-start
    # No B targets were used in either of the preceding steps.
    if record:
        write(root/'teaching/b-choices.json', dict(strategy=model['A'], choices=locked))
    counts.update(target_counts(b, feedback, future, records, key))
    correct = sum(sum((records[r['id'], (choice['A'],)]['gap'] > 0) == (key[r['id']] == 'Yes')
                      for r in future if r['id'][:3] == j) for j, choice in locked.items())
    started = clock()
    model.update(fit_strategies(feedback, counts, ('B', 'AB')))
    policies = decide(feedback, model)
    fit_b = clock()-started
    check(all(policies[j]['A'] == locked[j]['A'] for j in b), 'changed A strategy')
    if record:
        write(root/'teaching/fit.json', dict(fit_and_predict_a_ns=fit_a, update_and_predict_ns=fit_b,
                                            A_on_B=correct))
    return model, policies, dict(strategy=model['A'], choices=locked), correct


def select(folder):
    # Loads exactly two files. Neither the demonstration outputs nor any future prompts are inputs.
    model = get(folder/'strategy.json')
    support = get(folder/'support.json')
    check(set(support) == set(by_job(series('evaluation'))), 'unfamiliar jobs')
    return decide(support, model)


def effect(a, b, group):
    gains = [sum(x and not y for x, y in zip(a[j], b[j], strict=True)) for j in group]
    losses = [sum(y and not x for x, y in zip(a[j], b[j], strict=True)) for j in group]
    changes = [x-y for x, y in zip(gains, losses, strict=True)]
    n = sum(changes)
    return dict(gains=sum(gains), losses=sum(losses), net=n, better=sum(x > 0 for x in changes),
                worse=sum(x < 0 for x in changes),
                drop=[n-max(changes), n-min(changes)] if len(changes) > 1 else None)


def report(results, group):
    totals = {m: sum(sum(values[j]) for j in group) for m, values in results.items()}
    contrasts = {first: {m: effect(results[first], values, group) for m, values in results.items()}
                 for first in ('AB', 'A', 'correction', 'confirmation')}
    c, h = results['correction'], results['confirmation']
    best = sum(max(sum(c[j]), sum(h[j])) for j in group)
    up = sum(sum(c[j]) > sum(h[j]) for j in group)
    down = sum(sum(c[j]) < sum(h[j]) for j in group)
    room = best-max(totals['correction'], totals['confirmation'])
    return dict(jobs=len(group), totals=totals, contrasts=contrasts, upper=best,
                room=room, correction_wins=up, confirmation_wins=down,
                uniform_mean=(totals['correction']+totals['confirmation'])/2)


def summarize(root, phase):
    evaluation = phase == 'evaluation'
    name = 'test' if evaluation else 'teach'
    folder = root/phase
    feedback, future, records, base = panels(root, phase)
    model, policies = get(folder/'strategy.json'), get(folder/'policy.json')
    check(policies == decide(feedback, model), 'locked choices')
    if evaluation:
        check(model == get(root/'teaching/strategy.json') and
              get(root/'teaching/report.json')['continue_to_C'], 'no teaching clearance')
    reference = get(ORIGINAL/(name+'.json'))
    peer = {r['id']: r for r in map(json.loads, (ORIGINAL/name/'peer/calls.jsonl').read_text().splitlines())}
    cal = get(ORIGINAL/'model.json')['cal']
    results, costs = {}, {}
    for row in future:
        rid = row['id']
        j = rid[:3]
        g = base[rid]['gap']
        votes = dict(plain=g > 0, calibrated=apply(cal, [expectation(g)]) > 0, Qwen=bool(peer[rid]['vote']))
        for m, keys in routes(feedback[j], row, evaluation, policies[j]).items():
            record = records[rid, keys]
            votes[m] = record['gap'] > 0
            costs.setdefault(m, Counter()).update({k: record[k] for k in
                ('forward_ns', 'render_ns', 'encode_ns', 'prompt_bytes', 'tokens')})
        for m, vote in votes.items():
            results.setdefault(m, {}).setdefault(j, []).append(vote == (reference[rid] == 'Yes'))
    counts = {j: {m: sum(v[j]) for m, v in results.items() if m not in ('calibrated', 'Qwen')}
              for j in feedback}
    independent = json.loads(subprocess.check_output([sys.executable, '-I', '-B', HERE/'independent.py',
        ORIGINAL, phase, folder/'out/probes.jsonl', folder/'policy.json']))
    check(independent == {'by_job': counts}, 'independent recount')
    paired = [j for j, v in feedback.items() if len(set(options(v)[0].values())) == 2]
    total = report(results, list(feedback))
    out = dict(by_job=counts, overall=total, paired=report(results, paired), costs=costs)
    if evaluation:
        out['screen'] = all(total['contrasts']['AB'][m]['net'] >= 3 and
                            total['contrasts']['AB'][m]['drop'][0] > 0
                            for m in ('plain', 'last', 'correction', 'confirmation'))
    else:
        for k, group in [('A', 'lens'), ('B', 'learn')]:
            out[k] = report(results, by_job(order()[group]))
        check(out['B']['totals']['A'] == get(folder/'fit.json')['A_on_B'], 'B score')
        out['continue_to_C'] = bool(total['room'] >= 3 and
                                    total['correction_wins'] and total['confirmation_wins'])
    return out


if __name__ == '__main__':
    action = sys.argv[1]
    evidence = Path(sys.argv[2])
    if action == 'learn':
        strategy, choices, _, _ = learn(evidence, True)
        write(evidence/'teaching/strategy.json', strategy)
        write(evidence/'teaching/policy.json', choices)
    elif action == 'lock':
        target = evidence/'evaluation'
        check(get(evidence/'teaching/report.json')['continue_to_C'], 'teaching stop')
        write(target/'strategy.json', get(evidence/'teaching/strategy.json'))
        write(target/'policy.json', select(target))
    else:
        check(action in ('teaching', 'evaluation'), 'stage')
        analysis = summarize(evidence, action)
        write(evidence/action/'report.json', analysis)
        print(analysis['overall']['totals'], 'room', analysis['overall']['room'],
              'paired jobs', analysis['paired']['jobs'])
        print('continue', analysis.get('continue_to_C'), 'screen', analysis.get('screen'))
