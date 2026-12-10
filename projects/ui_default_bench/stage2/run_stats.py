"""Per-run numbers for the Stage 2 comparison, from the archived run records.

Usage: python3 run_stats.py <dir holding ui-bench-stage2/runs>   (prints RUN-STATS.md)

Reads only each run's usage (<step>.json), score (score.<step>.json) and timing
(measure.<step>.json) records. It reads no hidden check and no submitted code.
"""
import json, statistics as st, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'
STEPS = ['release', 'change1', 'change2']
ARMS = [('v2', 'Vanilla'), ('r2', 'React')]
REPS = [1, 2, 3, 4]


def load(arm, rep, name):
    with open(f'{ROOT}/ui-bench-stage2/runs/editor-{arm}-{rep}/{name}') as f:
        return json.load(f)


G = {(a, r, s): (load(a, r, f'{s}.json'), load(a, r, f'score.{s}.json'), load(a, r, f'measure.{s}.json'))
     for a, _ in ARMS for r in REPS for s in STEPS}


def per(fn, steps):
    return {a: [sum(fn(*G[(a, r, s)]) for s in steps) for r in REPS] for a, _ in ARMS}


def q75(v):
    return st.quantiles(sorted(v), n=4, method='inclusive')[2]


ALL, LAST = STEPS, ['change2']
MEASURES = [
    ('Output tokens, three steps', ALL, lambda a, s, m: a['agent']['tokens']['output'], 0),
    ('All tokens processed, three steps', ALL, lambda a, s, m: sum(a['agent']['tokens'].values()), 0),
    ('Lines added, three steps', ALL, lambda a, s, m: s['authored']['added'], 0),
    ('Agent turns, three steps', ALL, lambda a, s, m: a['agent']['turns'], 0),
    ('Agent working seconds, three steps', ALL, lambda a, s, m: a['agent']['wallSeconds'], 1),
    ('Cost in USD, three steps', ALL, lambda a, s, m: a['agent']['costUsd'], 2),
    ('Output tokens, build', ['release'], lambda a, s, m: a['agent']['tokens']['output'], 0),
    ('Lines added, build', ['release'], lambda a, s, m: s['authored']['added'], 0),
    ('Output tokens, first change', ['change1'], lambda a, s, m: a['agent']['tokens']['output'], 0),
    ('Lines added, first change', ['change1'], lambda a, s, m: s['authored']['added'], 0),
    ('Output tokens, second change', ['change2'], lambda a, s, m: a['agent']['tokens']['output'], 0),
    ('Lines added, second change', ['change2'], lambda a, s, m: s['authored']['added'], 0),
    ('Gzipped JavaScript bytes, finished app', LAST, lambda a, s, m: s['shipped']['js']['gzipBytes'], 0),
    ('JavaScript bytes, finished app', LAST, lambda a, s, m: s['shipped']['js']['bytes'], 0),
    ('Gzipped total bytes, finished app', LAST, lambda a, s, m: s['shipped']['total']['gzipBytes'], 0),
    ('Cold ready ms, finished app', LAST, lambda a, s, m: m['metrics']['coldReadyMs'], 1),
    ('Typing delay p75 ms, finished app', LAST, lambda a, s, m: m['metrics']['inputToPaintP75Ms'], 1),
    ('Typing delay p95 ms, finished app', LAST, lambda a, s, m: m['metrics']['inputToPaintP95Ms'], 1),
    ('JavaScript heap MB after timing, finished app', LAST, lambda a, s, m: m['metrics']['retention']['batches'][-1]['heapMB'], 2),
    ('Event listeners, finished app', LAST, lambda a, s, m: m['metrics']['retention']['batches'][-1]['listeners'], 0),
    ('DOM nodes, finished app', LAST, lambda a, s, m: m['metrics']['retention']['batches'][-1]['nodes'], 0),
]

print('# Stage 2: every run\'s numbers\n')
print('Four runs per starter. Each row gives the four runs in round order, then their median, mean')
print('and 75th percentile (inclusive method, so close to the second-highest run). Printed by')
print('[run_stats.py](run_stats.py) from the archived run records named in [RESULT.md](RESULT.md#raw-records).')
print('"Three steps" sums the build and both changes for one run. The heap, listener and node counts')
print('are the last of three samples taken during the timing run.\n')
print('| Measure | Starter | Run 1 | Run 2 | Run 3 | Run 4 | Median | Mean | 75th pct |')
print('| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
for label, steps, fn, dp in MEASURES:
    vals = per(fn, steps)
    f = lambda x: f'{x:,.{dp}f}'
    for a, name in ARMS:
        v = vals[a]
        print(f'| {label} | {name} | ' + ' | '.join(f(x) for x in v) + f' | {f(st.median(v))} | {f(st.mean(v))} | {f(q75(v))} |')
