"""Post-study accounting for missed opportunities. No model fitting or selection."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read(name, manifest):
    pins = dict(line.split(maxsplit=1)[::-1] for line in (ROOT / manifest).read_text().splitlines())
    data = (ROOT / name).read_bytes()
    if sha256(data).hexdigest() != pins[name]:
        raise ValueError(name)
    return data


def audit():
    def records(name):
        return list(map(json.loads, read('../local_selection/' + name + '.jsonl',
                                        'INPUTS.sha256').splitlines()))

    grades = records('grades')
    predictions = records('predictions')
    calls = json.loads(read('traces.json', 'RESULT.sha256'))['batches']['carry']
    by_job = defaultdict(list)
    for g, p in zip(grades, predictions, strict=True):
        if g['id'] != p['id']:
            raise ValueError('Mismatched request')
        by_job[p['id'].split('-')[0]].append((g, p))
    jobs = sorted(by_job)
    if (len(jobs) != 20 or any(len(v) != 8 for v in by_job.values())
            or len({g['id'] for g in grades}) != 160 or len(calls) != 32):
        raise ValueError('Incomplete replay')

    rescues = []
    losses = local_misses = called_misses = 0
    for i, call in enumerate(calls):
        group, turn = divmod(i, 8)
        batch = [by_job[j][turn] for j in jobs[group*5:group*5+5]]
        if ((group, turn) != (call['group'], call['turn'])
                or call['id'] not in {None, *(g['id'] for g, _ in batch)}):
            raise ValueError('Invalid batch')
        for g, p in batch:
            local = p['choices']['margin']
            missed = local != g['truth']
            local_misses += missed
            losses += not missed and g['peer'] != g['truth']
            if g['id'] == call['id']:
                if (local, g['peer']) != (call['local'], call['answer']):
                    raise ValueError('Mismatched consultation')
                called_misses += missed
            if missed and g['peer'] == g['truth']:
                agree = p['choices']['inkling'] == p['choices']['rules']
                rescues.append((group + 1, turn + 1, g['id'], agree, call['id']))

    for row in rescues:
        print(*row)
    available = {(g, t) for g, t, *_ in rescues}
    print('Local misses', local_misses, 'selected', called_misses)
    print('Possible repairs', len(rescues), 'distinct batches', len(available),
          'local agreement', sum(r[3] for r in rescues))
    print('Skipped batches', len({r[:2] for r in rescues if r[4] is None}),
          'other request', len({r[:2] for r in rescues if r[4] and r[4] != r[2]}))
    print('Correct local answers Qwen would spoil', losses)


if __name__ == '__main__':
    audit()
