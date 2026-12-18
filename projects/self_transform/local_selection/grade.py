"""Grade a saved run against the open v16 records. All ceilings use hindsight."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import json
import sys

from predict import checked, packed, require, confirm_order


def read(name):
    return json.loads(checked(name).read_bytes())


def answers(ids):
    def key(label):
        return read('receipts/open/' + label + '.json')
    author, judge = key('author/key'), key('judge/key')
    resolved = key('resolver/key')
    disputed = set(key('judge/ambiguous')) | {k for k in author if author[k] != judge[k]}
    require(disputed == set(resolved), 'resolver coverage')
    return {k: resolved.get(k, author[k]) for k in ids}


def compare(rows, policy, control):
    net = Counter()
    repairs = spoiled = changed = correct = 0
    for row in rows:
        chosen = row['choices'][policy]
        original = row['choices'][control]
        hit = chosen == row['truth']
        was = original == row['truth']
        correct += hit
        repairs += hit and not was
        spoiled += was and not hit
        changed += chosen != original
        net[row['id'].split('-')[0]] += hit - was
    delta = repairs - spoiled
    return dict(correct=correct, changed=changed, repairs=repairs, spoiled=spoiled,
                net=delta, by_job=dict(net), jobs_up=sum(x > 0 for x in net.values()),
                jobs_down=sum(x < 0 for x in net.values()),
                omit_one=[delta - max(net.values()), delta - min(net.values())])


def possible(row, mix, peer):
    answers = [row['choices']['inkling']]
    if row['warned']:
        answers.append(row['choices']['rules'])
        if peer:
            answers.append(row['peer'])
    if mix:
        return all(any(a[j] == b for a in answers) for j, b in enumerate(row['truth']))
    return row['truth'] in answers


def grade(raw):
    rows = list(map(json.loads, raw.splitlines()))
    ids = [k for t, _, k in confirm_order() if t >= 16]
    ledger = read('ledger/comparison.json')
    require([r['id'] for r in rows] == ids == ledger['order'], 'schedule')
    truth = answers(ids)
    require(sha256(packed(truth)).hexdigest() == ledger['truth'], 'open truth hash')
    old = read('consult/sweep.json')['later_guesses']
    flags = read('options/predictions.json')['direct']['rows'][320:]
    with ZipFile(checked('receipts/queues/cache.zip')) as z:
        cache = json.loads(z.read('stream/predictions.json'))
    methods = ledger['methods']
    policies = sorted(rows[0]['choices'])
    for i, r in enumerate(rows):
        uid, p = r['id'], r['choices']
        r.update(truth=truth[uid], peer=methods['larger_examples']['answers'][i])
        require(r['warned'] == (not flags[i]['fixed']), 'confidence gate')
        require(p['inkling'] == methods['direct']['answers'][i] == cache['base'][uid]
                and p['rules'] == methods['application']['answers'][i], 'local controls')
        require(r['calibrated_vote'] == cache['calibrate'][uid], 'calibration parity')
        require(p['margin'] == old[uid], 'historical fallback parity')
        require(sorted(p) == policies, 'policy coverage')
        for name, answer in p.items():
            require(answer in ('00', '01', '10', '11'), 'bad prediction')
            if name == 'rules':
                continue
            require(r['warned'] or answer == p['inkling'], 'unflagged edit')
            options = [p['inkling'], p['rules']]
            if name.endswith('_whole') or name == 'fallback':
                require(answer in options, 'mixed whole answer')
            require(all(a in (x, y) for a, (x, y) in zip(answer, zip(*options))), 'nonlocal bit')

    bounds = {scope: {source: sum(possible(r, mix, peer) for r in rows)
                      for source, peer in [('local', False), ('with_peer', True)]}
              for scope, mix in [('whole', False), ('per_decision', True)]}
    primary = {name: compare(rows, 'internal', name) for name in ('margin', 'calibrated')}
    metrics = {name: compare(rows, name, 'inkling') for name in policies}
    overlap = {scope: [r['id'] for r in rows if possible(r, mix, True) and not possible(r, mix, False)]
               for scope, mix in [('whole', False), ('per_decision', True)]}
    mixed = [r['id'] for r in rows if possible(r, True, False) and not possible(r, False, False)]
    summary = dict(predictions_sha256=sha256(raw).hexdigest(), n=len(ids),
                   warned=sum(r['warned'] for r in rows), bounds=bounds, peer_only=overlap,
                   mixed_only=mixed, against_inkling=metrics, primary=primary,
                   advance=all(d['net'] >= 2 and d['omit_one'][0] > 0 for d in primary.values()),
                   answers_sha256={name: sha256(''.join(r['choices'][name] for r in rows).encode()).hexdigest()
                                   for name in policies})
    return summary, rows


def main(folder):
    summary, rows = grade((folder / 'predictions.jsonl').read_bytes())
    with (folder / 'grades.jsonl').open('xb') as f:
        for row in rows:
            f.write(packed(dict(id=row['id'], truth=row['truth'], peer=row['peer'],
                                correct=[m for m, a in row['choices'].items() if a == row['truth']])))
    with (folder / 'summary.json').open('x') as f:
        print(json.dumps(summary, indent=2, sort_keys=True), file=f)
    print('Compared with Inkling: correct, changed, repaired, spoiled')
    for name, d in summary['against_inkling'].items():
        print(name, d['correct'], d['changed'], d['repairs'], d['spoiled'])
    for k in ('primary', 'advance', 'bounds', 'peer_only', 'mixed_only', 'answers_sha256'):
        print(k, summary[k])


if __name__ == '__main__':
    main(Path(sys.argv[1]))
