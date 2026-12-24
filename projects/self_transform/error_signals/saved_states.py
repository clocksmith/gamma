"""Development evidence only. Does a fitted probe on Inkling's own states find errors that its scores miss?

The open recording behind consultation/RESULT.md: 480 requests, two Yes or No questions each, 20 jobs, with the state after block visits
6, 18, 30, 42 and 48 and the last state before the answer. Each request saw the job's earlier corrected examples. No model is run.
usage: python3 saved_states.py SELF_TRANSFORM_FOLDER samples.f32
"""
import json
import sys
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

import numpy as np

import compare
from compare import cross, report

ROOT, RAW = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(ROOT/'inkling_warp_v16'))
from chronology import order  # noqa: E402

with ZipFile(ROOT/'inkling_warp_v16/resident/direct-history.zip') as z:
    events = [json.loads(x) for x in z.read('events.jsonl').splitlines()]
    assert sha256(RAW.read_bytes()).hexdigest() + '  samples.f32' in z.read('checks.sha256').decode()
data = np.frombuffer(RAW.read_bytes(), '<f4').reshape(500, 2, 6, 2304)
said = [e for e in events if e['event'] == 'predicted' and not e['repeat']]
told = [e for e in events if e['event'] == 'feedback' and not e['repeat']]
truth = {g['id']: g['truth'] for g in map(json.loads, (ROOT/'local_selection/grades.jsonl').read_text().splitlines())}
wrong, jobs, conf, seen, states = [], [], [], [], []
for i, ((turn, job, rid), s, f) in enumerate(zip(order(), said, told, strict=True)):
    label = f['label'] if turn < 16 else truth[rid]
    for k in (0, 1):
        no, yes = s['fields'][k]['scores']
        gap = yes - no
        assert (gap > 0) == (s['fields'][k]['chosen'] == '1')
        wrong.append(label[k] != s['fields'][k]['chosen'])
        jobs.append(job)
        conf.append([abs(gap), 1/(1 + np.exp(-abs(gap))), max(no, yes), float(gap > 0)])
        seen.append([turn, np.log1p(turn)])
        states.append(data[i, k])
wrong, jobs, conf, seen = np.array(wrong), np.array(jobs), np.array(conf), np.array(seen, float)
x = np.array(states, np.float64)
x = x/np.linalg.norm(x, axis=-1, keepdims=True)
vote = np.where(conf[:, 3] > 0, 1., -1.)[:, None]
plain = np.hstack([conf, seen])


def probe(*visits):
    """States oriented by the vote as well as plain, because 'wrong' flips its direction when the vote flips."""
    s = np.hstack([x[:, v] for v in visits])
    s = s - s.mean(0)
    return np.hstack([s, s*vote])


def main():
    methods = {'margin alone, no fit': -conf[:, 0], 'ordinary confidence, fitted': cross(plain, wrong, jobs)}
    rival = methods['ordinary confidence, fitted']
    compare.STRENGTHS = (1e-7, 1e-6, 1e-5, 1e-4, 1e-3)  # thousands of columns want a far stronger pull to zero
    logit = np.log(rival/(1 - rival))
    for name, visits in {'visit 18, end of pass 1': [1], 'visit 30, end of pass 2': [2], 'visit 42, end of pass 3': [3], 'last state': [5], 'all three passes': [1, 2, 3]}.items():
        p = cross(probe(*visits), wrong, jobs)
        methods['probe on ' + name] = p
        methods['  and confidence, equal weight'  + ' '*len(methods)] = logit + np.log(p/(1 - p))
    report('two-option decisions with states', wrong, jobs, methods, 'ordinary confidence, fitted')


if __name__ == '__main__':
    main()
