"""Development evidence only. Do the scores after passes 1 and 2 find errors that the final scores miss?

Saved helper-screen answers: 480 requests in 40 jobs, 5 to 8 options, answer forced at once, 250 wrong. No model is run.
Every method is a logistic fit on other jobs only, with the same settings, so the rival is calibrated as hard as the signal.
usage: python3 saved_choices.py SELF_TRANSFORM_FOLDER
"""
import json
import sys
from pathlib import Path

import numpy as np

from compare import cross, report

ROOT = Path(sys.argv[1])/'helper_screen/evidence'
lines = lambda p: [json.loads(x) for x in Path(p).read_text().splitlines()]


def soft(s):
    w = np.exp(np.array(s) - max(s))
    return w/w.sum()


def output(s):
    """Everything simple that the scores at one place give: margin, top probability, entropy, top score, number of options."""
    p, top = np.sort(soft(s))[::-1], np.sort(s)[::-1]
    return [top[0] - top[1], p[0], float(-(p*np.log(p + 1e-12)).sum()), top[0], len(s)]


def passes(scores, choice):
    """What the earlier passes add: their vote against the final one, their probability for the final option, and how far they moved."""
    last, out = soft(scores[2]), []
    for k in (0, 1):
        p = soft(scores[k])
        m = (p + last)/2
        js = float((p*np.log((p + 1e-12)/m) + last*np.log((last + 1e-12)/m)).sum()/2)
        out += [float(choice[k] == choice[2]), p[choice[2]], output(scores[k])[0], js]
    return out


rows = {r['id']: r for r in lines(ROOT/'run/inkling/local.jsonl')}
asked, jobs, wrong, conf, inner = [], [], [], [], []
for part in 'ab':
    key = json.loads((ROOT/part/'key.json').read_text())
    for r in lines(ROOT/part/'requests.jsonl'):
        x = rows[r['id']]
        asked.append(r['id'])
        jobs.append(r['id'].split('-')[0])
        wrong.append(r['options'][x['choice'][2]] != key[r['id']])
        conf.append(output(x['scores'][2]))
        inner.append(passes(x['scores'], x['choice']))
wrong, conf, inner, jobs = np.array(wrong), np.array(conf), np.array(inner), np.array(jobs)
methods = {
    'margin alone, no fit': -conf[:, 0],
    'top probability, no fit': -conf[:, 1],
    'pass 2 disagrees, then margin': 100*(1 - inner[:, 4]) - conf[:, 0],
    'ordinary confidence, fitted': cross(conf, wrong, jobs),
    'passes alone, fitted': cross(inner, wrong, jobs),
    'confidence and passes, fitted': cross(np.hstack([conf, inner]), wrong, jobs),
}
if __name__ == '__main__':
    report('helper screen, forced answers', wrong, jobs, methods, 'ordinary confidence, fitted')
