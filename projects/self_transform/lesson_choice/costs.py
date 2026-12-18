"""Reconcile physical costs with the portions attributable to each fixed strategy."""
import json
import sys

from assess import HERE, ORIGINAL, panels
from common import check, write
from context import get
from ledger import cohort, validate
from lessons import routes


def prior(phase, support, future):
    """Recover the original feedback and plain-model costs without running the models again."""
    name = {'teaching': 'teach', 'evaluation': 'test'}[phase]
    raw, peer, _, _, _ = validate(ORIGINAL, name)
    index = {r['id']: k for k, r in enumerate(raw)}
    first = [index[r['id']] for job in support.values() for r in job]
    later = [index[r['id']] for r in future]
    check(len(first) == len(later) == 120 and sorted(first+later) == list(range(240)), 'partition')

    def local(indices):
        return dict(calls=len(indices), tokens=sum(raw[i]['tokens'] for i in indices),
                    wall_ns=sum(raw[i]['ns']['original']+raw[i]['ns']['render'] for i in indices))

    return dict(feedback=local(first), later=local(later), later_peer=cohort(peer, later))


def tally(folder):
    phase = folder.name
    support, future, data, _ = panels(folder.parent, phase)
    ledger = get(folder/'out/ledger.json')
    receipt = get(folder/'out/receipt.json')
    check(ledger['elapsed_ns'] == sum(ledger[k] for k in ('prepare_ns', 'verify_ns', 'run_ns')),
          'worker timers')
    service = sum(sum(row[k] for k in ('forward_ns', 'render_ns', 'encode_ns', 'select_ns'))
                  for row in data.values())
    controls = sum(r['elapsed_ns'] for key in ('original', 'repeated') for r in receipt[key])
    check(service <= receipt['serving_ns'] and receipt['serving_ns'] + controls +
          receipt['load_ns'] <= receipt['elapsed_ns'] <= ledger['run_ns'], 'worker components')

    # Every method is billed for the full model input, even when two policies chose the same lesson.
    report = get(folder/'report.json')
    files = get(folder/'files.json')
    policies = get(folder/'policy.json')
    rows = {}
    for r in future:
        rid = r['id']
        j = rid[:3]
        for method, selected in routes(support[j], r, phase == 'evaluation', policies[j]).items():
            rows.setdefault(method, []).append(data[rid, selected])
    check(set(rows) == set(files) == set(report['costs']), 'strategy coverage')
    amounts = {}
    for method, records in rows.items():
        d = files[method]
        check(len(records) == d['requests'] == 120 and d['removals'] == d['restorations'] == 20,
              'storage coverage')
        fields = ('forward_ns', 'render_ns', 'encode_ns', 'tokens', 'prompt_bytes')
        totals = {k: sum(row[k] for row in records) for k in fields}
        check(report['costs'][method] == totals, 'component sums')
        # Read/retrieve are separate from constructing prompts. The verifier's second render is
        # already inside service_ns, so report those costs separately from the model inputs.
        amounts[method] = dict(prefill_ns=sum(totals[k] for k in fields[:3]),
             tokens=totals['tokens'], prompt_bytes=totals['prompt_bytes'],
             stored_bytes=d['retained_bytes'], temporary_bytes=d['max_backup_bytes'],
             save_and_verify_ns=d['write_ns']+d['verify_ns'],
             lookup_ns=d['lookup_ns']+d['nearest_ns'], file_replay_ns=d['service_ns'],
             remove_ns=d['remove_ns'], restore_ns=d['restore_ns'], audit_ns=d['audit_ns'])
    host = {k: get(folder/(k+'-time.json'))['wall_ns'] for k in ('prepare', 'select', 'grade', 'files')}
    return dict(reused=prior(phase, support, future), by_method=amounts, host_ns=host,
                worker_ns=ledger['elapsed_ns'], distinct_requests=receipt['rows'],
                control_ns=controls, physical_serving_ns=receipt['serving_ns'],
                peak_bytes=receipt['peak_bytes'], strategy_bytes=(folder/'strategy.json').stat().st_size)


if __name__ == '__main__':
    folder = HERE/'evidence'/sys.argv[1]
    check(folder.name in ('teaching', 'evaluation'), 'phase')
    result = tally(folder)
    if sys.argv[2:] == ['--save']:
        write(folder/'costs.json', result)
    else:
        check(get(folder/'costs.json') == result, 'cost accounting')
    print(json.dumps(result['reused']), 'worker seconds', result['worker_ns']/1e9)
