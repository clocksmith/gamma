"""Compare physical requests with locked decisions. No reference key is needed."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import check, order, sha, write
from policy import checked_peer, read_rows
from route import METHODS, schedule


def read(folder, key):
    return json.loads((folder/key).read_bytes())


def fingerprint(root):
    files = ('test.jsonl', 'model.json', 'lenses.json')
    data = ''.join(sha(root/name) + '  ' + name + '\n' for name in files)
    return sha256(data.encode()).hexdigest()


def compare(row, a, b, plan, arm):
    check(row['id'] == a['id'] == b['id'] == plan['id'], 'request order')
    check(row['prompt'] == a['prompt_sha'] and row['tokens'] == a['tokens'], 'input mismatch')
    check(row['gap'] == a['gap'] and row['local'] == plan['local'], 'local mismatch')
    check(row['readout'] == (a['C'] if arm == 'FC' else None), 'C mismatch')
    check((row['read_ns'] > 0) == (arm == 'FC'), 'extra work')
    check(row['attempted'] == row['selected'] == bool(plan['selected'][arm]), 'selection')
    prob_change = 0.
    if row['selected']:
        reply = row['helper']
        checked_peer(reply)
        for k in ('id', 'vote', 'tokens', 'bytes', 'prompt_sha'):
            check(reply[k] == b[k], 'helper '+k)
        check(reply['timing'].get('cache_n', 0) == 0, 'cached context')
        check(row['adopted'] == (arm == 'A' or bool(plan['adopt'][arm])), 'adoption')
        prob_change = abs(reply['yes']-b['yes'])
    else:
        check({'adopted', 'helper', 'call_ns', 'adopt_ns'}.isdisjoint(row), 'unselected response')
    check(row['final'] == (b['vote'] if row.get('adopted') else row['local']), 'final vote')
    return abs(row['score']-plan['scores'][arm]), prob_change


def verify_times(batch):
    # The nested costs are measurements inside the outer timers, never additive charges.
    rows = batch['rows']
    for row in rows:
        check(row['inference_ns'] >= row['render_ns']+row['read_ns'] > 0
              and row['predict_ns'] >= 0 and row['read_ns'] >= 0 and row['render_ns'] > 0,
              'local timing')
        if row['attempted']:
            check(row['call_ns'] >= row['helper']['socket_ns'] > 0 and row['adopt_ns'] >= 0,
                  'consultation timing')
    check(batch['ready_ns'] >= sum(r['inference_ns']+r['predict_ns'] for r in rows),
          'local total')
    check(batch['serving_ns'] >= sum(r['call_ns']+r['adopt_ns'] for r in rows if r['attempted']),
          'consultation total')
    check(batch['rank_ns'] >= 0 and batch['plan_write_ns'] > 0 and
          sum(batch[k] for k in ('ready_ns', 'rank_ns', 'plan_write_ns', 'serving_ns'))
          == batch['batch_ns'], 'batch accounting')


def audit(root, folder):
    # This checker deliberately cannot call either model.
    ids = order()['test']
    local = read_rows(root/'test/local/local.jsonl', ids)
    peer = read_rows(root/'test/peer/calls.jsonl', ids)
    plans = read(root, 'decisions.json')
    events = list(map(json.loads, (folder/'log.jsonl').read_text().splitlines()))
    batches = list(map(json.loads, (folder/'batches.jsonl').read_text().splitlines()))
    meta, ledger = read(folder, 'receipt.json'), read(folder, 'ledger.json')
    check(meta['actions'] == sha(folder/'log.jsonl') and
          meta['batches'] == sha(folder/'batches.jsonl') and
          ledger['receipt'] == sha(folder/'receipt.json'), 'receipt bindings')
    check(ledger['inputs'] == fingerprint(root) and meta['policy'] == sha(root/'model.json')
          and meta['data'] == sha(root/'test.jsonl')
          and ledger['sources'] == sha(Path(__file__).parent/'LIVE.sha256'), 'inputs')
    check(ledger['verified'] == sha(folder/'verified.json') == sha(root/'test/verified.json'),
          'checkpoint integrity')
    check(meta['peer_exit'] == 0, 'helper exit')
    native = read(root, 'test/local/receipt.json')
    check(meta['readout'] == native['fit']['readout.npy'], 'readout')
    for k in ('model', 'tokenizer', 'torch', 'expert', 'numpy'):
        check(meta[k] == native[k], k)
    helper = read(root, 'test/peer/receipt.json')
    for k in ('weights', 'tokens', 'argv', 'program', 'libraries'):
        check(meta[k] == helper[k], k)
    expected = []
    differences = []
    for j, ((i, arm), batch) in enumerate(zip(schedule(), batches, strict=True)):
        check(i == batch['index'] and arm == batch['arm'] and len(batch['rows']) == 20, 'batch')
        proposed = [{k: r[k] for k in ('id', 'selected', 'local', 'score')} for r in batch['rows']]
        expected.append(dict(batch=j, event='planned', payload=proposed))
        expected.extend(dict(batch=j, event='attempt', payload=r['id']) for r in proposed if r['selected'])
        check(sum(r['selected'] for r in proposed) == 5, 'call budget')
        for t, row in enumerate(batch['rows'], start=20*i):
            differences.append(compare(row, local[t], peer[t], plans[t], arm))
        verify_times(batch)
    check(sum(b['batch_ns'] for b in batches) <= meta['service_ns'], 'service time')
    check(meta['startup_ns'] >= meta['peer_verify_ns']+meta['peer_load_ns']+meta['load_ns'],
          'load time')
    check(ledger['process_ns'] >= meta['elapsed_ns'] >=
          sum(meta[k] for k in ('startup_ns', 'service_ns', 'release_ns', 'peer_close_ns', 'peer_recheck_ns')),
          'resident total')
    check(ledger['elapsed_ns'] == ledger['compile_ns']+ledger['verify_ns']+ledger['process_ns'],
          'worker total')
    check(events == expected, 'incorrect event order')
    rss = [meta['before']] + [b['memory'] for b in batches]
    result = dict(exact_choices=len(differences), calls=len(events)-len(batches),
                  max_score_difference=max(v[0] for v in differences),
                  max_probability_difference=max(v[1] for v in differences),
                  sampled_rss_bytes=max(s['local']+s['peer'] for s in rss),
                  peak_bound_bytes=max(s['local_hwm']+s['peer_hwm'] for s in rss),
                  components={})
    for arm in METHODS:
        group = [b for b in batches if b['arm'] == arm]
        items = [r for b in group for r in b['rows']]
        calls = [r for r in items if r['attempted']]
        totals = {k: sum(r.get(k, 0) for r in items) for k in
                  ('inference_ns', 'predict_ns', 'read_ns', 'render_ns', 'call_ns', 'adopt_ns')}
        totals.update({k: sum(b[k] for b in group) for k in
                       ('batch_ns', 'ready_ns', 'rank_ns', 'plan_write_ns', 'serving_ns')})
        totals.update(requests=len(items), attempted=len(calls), accepted=sum(r['adopted'] for r in calls),
                      changed=sum(r['local'] != r['final'] for r in items),
                      rounds_ns=[b['batch_ns'] for b in group],
                      context_bytes=sum(r['helper']['bytes'] for r in calls),
                      context_tokens=sum(r['helper']['tokens'] for r in calls),
                      socket_ns=sum(r['helper']['socket_ns'] for r in calls))
        result['components'][arm] = totals
    return result


if __name__ == '__main__':
    dest = Path(sys.argv[2])
    result = audit(Path(sys.argv[1]), dest)
    write(dest/'audit.json', result)
    print(json.dumps(result, indent=2))
