"""Price observed physical work and the subsets selected by each frozen method."""
from pathlib import Path
import json
from statistics import median
import sys

from common import check, order, sha, write
from policy import ARMS, READS, gate, read_rows


def load(root, name):
    return json.loads((root/name).read_bytes())


def validate(root, phase):
    seq = order()
    ids = seq['lens']+seq['learn'] if phase == 'teach' else seq['test']
    pins = load(Path(__file__).resolve().parent, 'CASES.json')
    folder = root/phase
    worker = sha(Path(__file__).resolve().parent/'WORKER.sha256')
    costs = load(folder, 'ledger.json')
    native = load(folder, 'local/receipt.json')
    helper = load(folder, 'peer/receipt.json')
    check(costs['workers'] == worker and costs['local'] == sha(folder/'local/receipt.json'), 'worker pins')
    if phase == 'test':
        h = load(folder, 'helper.json')
        check(h['selection'] == sha(root/'choices.json') and h['workers'] == worker, 'selection')
        costs['peer'] = h['receipt']
        costs['peer_ns'] = h['peer_ns']
        costs['elapsed_ns'] += h['peer_ns']
        check(native['fit'] == load(root, 'teach/local/receipt.json')['fit'], 'changed lenses')
    check(costs['peer'] == sha(folder/'peer/receipt.json'), 'helper pins')
    check(native['data'] == helper['source'] == pins[phase+'.jsonl'] == sha(root/(phase+'.jsonl')),
          'inputs')
    check(sha(folder/'peer/calls.jsonl') == helper['digest'] and helper['calls'] == len(ids), 'calls')
    check(sha(folder/'local/local.jsonl') == native['choices'] and native['count'] == len(ids), 'answers')
    check(native['split'] == helper['split'] == phase, 'wrong phase')
    check(helper['exit'] == 0 and native['parity'] == ([0, 96, 239] if phase == 'teach'
          else [0, 239]), 'worker checks')
    a = read_rows(folder/'local/local.jsonl', ids)
    b = read_rows(folder/'peer/calls.jsonl', ids)
    check(all(q['timing'].get('cache_n', 0) == 0 and q['tokens'] > 0 and q['wall_ns'] > 0
              for q in b), 'missing timing or cached request')
    for i, r in enumerate(a):
        check(len(r['D']) == len(r['B']) == 3 and r['D'][-1] == r['gap'], 'Coda')
        if i >= 96 or phase == 'test':
            check(len(r['E']) == len(r['C']) == 3 and r['E'][-1] == r['gap'], 'trained projections')
    return a, b, costs, native, helper


def nanos(row, arm):
    t = row['ns']
    return 0 if arm == '0' else sum(t[arm]) if arm in 'DE' else t[arm]


def cohort(peer, indices):
    calls = [peer[i] for i in indices]
    return dict(calls=len(calls), tokens=sum(x['tokens'] for x in calls),
                prompt_bytes=sum(x['bytes'] for x in calls),
                call_ns=sum(x['wall_ns'] for x in calls), socket_ns=sum(x['socket_ns'] for x in calls))


def compute(root, phase):
    rows, replies, costs, native, helper = validate(root, phase)
    n = len(rows)
    base = [x['ns']['render']+x['ns']['original'] for x in rows]
    out = dict(actual=costs, all_replies=cohort(replies, range(n)), base_ns=sum(base),
               base_median_ns=median(base), inkling_tokens=sum(q['tokens'] for q in rows),
               peak_retained_early_sums_bytes=max(q['retained_bytes'] for q in rows),
               inkling_peak_bytes=native['peak_bytes'], helper_peak_bytes=helper['peak_bytes'],
               inkling_load_ns=native['load_ns'], helper_load_ns=helper['setup_ns'],
               helper_checks_ns=helper['verify_ns']+helper['recheck_ns'],
               phase_features_and_fit_ns=native['phase_features_ns']+native['train_ns'],
               reading={}, host={})
    for arm in READS[1:]:
        values = [nanos(r, arm) for r in rows if arm in r]
        out['reading'][arm] = dict(items=len(values), elapsed_ns=sum(values),
                                   median_ns=median(values), peak_ns=max(values))
    for stage, file in [('train', 'model'), ('choose', 'choices'), ('decide', 'decisions')]:
        if phase == 'teach' and stage != 'train' or phase == 'test' and stage == 'train':
            continue
        details = load(root, stage+'.json')
        check(details['digest'] == sha(root/(file+'.json')), stage)
        out['host'][stage] = details
    if phase == 'test':
        variants = {}
        plans = load(root, 'decisions.json')
        check([r['id'] for r in plans] == [r['id'] for r in rows], 'decision order')
        for m in ARMS:
            picks = [i for i, r in enumerate(plans) if r['selected'][m]]
            check(len(picks) == 60, 'call cap')
            for optional in ([False, True] if m.startswith('F') else [False]):
                selection = [i for i in picks if not optional or plans[i]['scores'][m] > 0]
                subset = cohort(replies, selection)
                branch = sum(nanos(r, gate(m)) for r in rows)
                key = m + ('-positive' if optional else '')
                summary = dict(subset, readout_ns=branch, component_ns=sum(base)+branch+subset['call_ns'])
                summary['declined'] = sum(1-plans[i]['adopt'][m] for i in selection)
                variants[key] = summary
        out['components'] = variants
    return out


if __name__ == '__main__':
    data = compute(Path(sys.argv[1]), sys.argv[2])
    write(sys.argv[3], data)
    print('worker seconds', data['actual']['elapsed_ns']/1e9,
          'base', data['base_ns']/1e9, 'peer', data['all_replies']['call_ns']/1e9,
          'branches', {k: round(v['elapsed_ns']/1e9, 3) for k, v in data['reading'].items()})
