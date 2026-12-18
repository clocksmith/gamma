"""Public replay. Online strategy updates see only selected and verified calls."""
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
from math import exp, prod, isfinite
from pathlib import Path
from time import perf_counter_ns
from zipfile import ZipFile
import json
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent
V16 = ROOT.parent / 'inkling_warp_v16'
PINS = {name: sha for sha, name in (line.split() for line in (ROOT/'INPUTS.sha256').read_text().splitlines())}
HISTORIES = {'full': 'resident/direct-history.zip',
             'selective': 'surprise/selective-full.zip', 'retrieval': 'receipts/queues/retrieve.zip'}
RANKS = ('confidence', 'disagreement', 'calibrated')


def pack(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def checked(name):
    file = V16/name
    require(sha256(file.read_bytes()).hexdigest() == PINS['../inkling_warp_v16/' + name], name)
    return file


def events(name):
    with ZipFile(checked(name)) as z:
        return list(map(json.loads, z.read(next(n for n in z.namelist() if n.endswith('events.jsonl'))).splitlines()))


def ridge(pairs, width):
    if not pairs:
        return np.zeros(width)
    inputs, targets = zip(*pairs)
    x = np.array(inputs)
    return np.linalg.solve(x.T @ x + 2 * np.eye(width), x.T @ targets)


def distance(a, b):
    return sum(x != y for x, y in zip(a, b, strict=True)) / 2


@dataclass(frozen=True)
class Request:
    uid: str
    job: str
    base: str
    rule: str
    local: str
    confidence: float
    disagreement: float
    calibrated: float

    def before(self):
        return (1., 1 - self.confidence, self.disagreement, distance(self.base, self.rule))

    def after(self, answer):
        return (*self.before(), distance(self.local, answer))


def local_predictions(fields, rule):
    base = ''.join(f['chosen'] for f in fields)
    gaps = [f['scores'][1] - f['scores'][0] for f in fields]
    require(len(gaps) == 2 and all(isfinite(g) and g != 0 for g in gaps)
            and base == ''.join(str(int(g > 0)) for g in gaps), 'bad vote')
    confidence = prod(1 / (1 + exp(-abs(g))) for g in gaps)
    local = ''.join(rule[i] if confidence < .90 and abs(g) < 1.5 else base[i]
                    for i, g in enumerate(gaps))
    return base, local, confidence


def prepare():
    checked('chronology.py')
    sys.path.insert(0, str(V16))
    from chronology import order
    schedule = order()
    rules = json.loads(checked('receipts/ordinary/predictions.json').read_bytes())['rule']
    js = json.loads((ROOT/'disagreement.json').read_bytes())['js']
    require(len(js) == 480 and all(0 <= d <= 1 for d in js), 'pass scores')
    training, rows, retention = [], [], {}
    for name, path in HISTORIES.items():
        log = events(path)
        draws = [r for r in log if r['event'] == 'predicted' and not r['repeat']]
        feedback = [r for r in log if r['event'] == 'feedback' and not r['repeat']]
        retention[name] = {}
        for i, ((turn, job, uid), event, check) in enumerate(zip(schedule, draws, feedback, strict=True)):
            require(event['job'] == job and event['i'] == check['i'] == i, 'record order')
            require((check['label'] is None) == (turn >= 16), 'label order')
            base, local, conf = local_predictions(event['fields'], rules[uid] if turn >= 16 else '00')
            if turn >= 16:
                retention[name][uid] = (base, local)
            if name != 'full':
                continue
            features = (1., 1 - conf, js[i])
            if turn < 16:
                training.append((features, int(base != check['label'])))
            else:
                if i == 320:
                    calibration = ridge(training, 3)
                rows.append(Request(uid, job, base, rules[uid], local, conf, js[i],
                                    float(calibration @ features)))
    prior = (ROOT/'../local_selection/predictions.jsonl').read_bytes()
    require(sha256(prior).hexdigest() == PINS['../local_selection/predictions.jsonl'], 'old file')
    for row, known in zip(rows, map(json.loads, prior.splitlines()), strict=True):
        require(row.uid == known['id'] and row.local == known['choices']['margin'], 'local parity')
    return schedule, rows, retention


def replies(schedule):
    peer = {}
    for r in events('giant/larger-160.zip'):
        if r['event'] == 'decision' and r['arm'] == 'examples':
            turn, job, uid = schedule[r['i']]
            require(turn >= 16 and uid not in peer and r['votes'] in ('00', '01', '10', '11'),
                    'bad peer record')
            peer[uid] = (r['votes'], r['tokens'], r['wall'])
    grades = (ROOT/'../local_selection/grades.jsonl').read_bytes()
    require(sha256(grades).hexdigest() == PINS['../local_selection/grades.jsonl'], 'old grades')
    targets = {}
    for g in map(json.loads, grades.splitlines()):
        require(g['peer'] == peer[g['id']][0], 'peer mismatch')
        targets[g['id']] = g['truth']
    require(set(peer) == set(targets) and len(targets) == 160, 'panel')
    return peer, targets


def batches(rows):
    by_job = defaultdict(list)
    for row in rows:
        by_job[row.job].append(row)
    jobs = sorted(by_job)
    require(len(jobs) == 20 and all(len(by_job[j]) == 8 for j in jobs), 'job coverage')
    for group in range(4):
        for turn in range(8):
            yield group, turn, [by_job[j][turn] for j in jobs[group*5:group*5+5]]


def risk(r, method):
    return 1 - r.confidence if method == 'confidence' else getattr(r, method)


class Strategy:
    """Only observed records are retained. Timesteps outside this book never train the policy."""
    def __init__(self):
        self.book = []

    def fit(self):
        return (ridge([(x, u) for job, x, u, y, v in self.book], 4),
                ridge([(y, v) for job, x, u, y, v in self.book], 5))

    def add(self, row, answer, label):
        gain = int(answer == label) - int(row.local == label)
        self.book.append((row.job, row.before(), gain - (.90 - row.confidence),
                          row.after(answer), gain))

    def forget(self, job):
        self.book = [item for item in self.book if item[0] != job]


def choose(batch, method, weights):
    if method in RANKS:
        return max(batch, key=lambda r: risk(r, method))
    def benefit(r):
        return .90 - r.confidence + weights @ r.before()
    best = max(batch, key=benefit)
    return best if benefit(best) > 0 else None


def simulate(rows, method, learn_adoption, ask, verify):
    policy, trace, evidence = Strategy(), [], []
    for group, turn, batch in batches(rows):
        if method == 'reset' and turn == 0:
            policy, evidence = Strategy(), []
        route, adoption = policy.fit()
        choice = choose(batch, method, route)
        if choice is None:
            trace.append(dict(group=group, turn=turn, id=None))
            continue
        answer, tokens, ns = ask(choice.uid)
        accept = not learn_adoption or float(adoption @ choice.after(answer)) >= 0
        trace.append(dict(group=group, turn=turn, id=choice.uid, accepted=accept,
                          local=choice.local, answer=answer, tokens=tokens, wall_ns=ns))
        # Feedback is disclosed only after both decisions, even if the reply was declined.
        label = verify(choice.uid)
        if learn_adoption:
            policy.add(choice, answer, label)
            evidence.append((choice, answer, label))
        if turn == 7 or method == 'reset':
            audit_removal(policy, evidence)
    audit_removal(policy, evidence)
    return trace


def audit_removal(policy, evidence):
    for job in {r.job for r, _, _ in evidence}:
        dropped, fresh = Strategy(), Strategy()
        dropped.book = list(policy.book)
        dropped.forget(job)
        for r, answer, label in evidence:
            if r.job != job:
                fresh.add(r, answer, label)
        require(dropped.book == fresh.book and all(np.array_equal(x, y) for x, y in
                zip(dropped.fit(), fresh.fit())), 'contribution removal')


def compare(actual, reference, truth):
    repairs = losses = correct = 0
    by_job = defaultdict(int)
    for key, y in truth.items():
        hit, old = actual[key] == y, reference[key] == y
        repairs += hit and not old
        losses += old and not hit
        correct += hit
        by_job[key.split('-')[0]] += hit - old
    return dict(correct=correct, repairs=repairs, losses=losses, job_net=dict(by_job))


def summarize(rows, trace, truth):
    original = {r.uid: r.local for r in rows}
    result = original.copy()
    offered = original.copy()
    calls = [v for v in trace if v['id']]
    for v in calls:
        offered[v['id']] = v['answer']
        if v['accepted']:
            result[v['id']] = v['answer']
    groups = []
    for g in range(4):
        called = [v for v in calls if v['group'] == g]
        group = {r.uid: truth[r.uid] for i, _, batch in batches(rows) if i == g for r in batch}
        groups.append(dict(calls=len(called), correct=sum(result[k] == y for k, y in group.items()),
                           local=sum(original[k] == y for k, y in group.items()),
                           tokens=sum(v['tokens'] for v in called), wall_ns=sum(v['wall_ns'] for v in called)))
    return dict(**compare(result, original, truth), calls=len(calls),
                rejected=sum(not v['accepted'] for v in calls),
                max_repairs=compare(offered, original, truth)['repairs'],
                tokens=sum(v['tokens'] for v in calls), wall_ns=sum(v['wall_ns'] for v in calls),
                groups=groups)


def study():
    schedule, rows, choices = prepare()
    flags = {m: [r.uid for r in sorted(rows, key=lambda r: -risk(r, m))[:55]] for m in RANKS}
    peer, truth = replies(schedule)
    policies = [(m, a) for m in RANKS for a in (False, True)]
    policies.extend([('frozen', False), ('reset', True), ('carry', True)])
    traces = {}
    for method, learn in policies:
        title = method + ('_learn' if method in RANKS and learn else '')
        traces[title] = simulate(rows, method, learn, peer.__getitem__, truth.__getitem__)
    results = {m: summarize(rows, t, truth) for m, t in traces.items()}
    retention = {}
    for m, pairs in choices.items():
        base, local = ({k: v[i] for k, v in pairs.items()} for i in (0, 1))
        retention[m] = dict(original=sum(base[k] == y for k, y in truth.items()),
                            **compare(local, base, truth))
    catches = {m: {name: sum(choices['full'][k][i] != truth[k] for k in ids)
                   for i, name in enumerate(('base', 'local'))} for m, ids in flags.items()}
    carry = results['carry']
    advance = carry['correct'] >= retention['full']['correct'] + 2 and all(
        carry['correct'] >= v['correct'] + 2 and carry['calls'] <= v['calls']
        for m, v in results.items() if m not in ('carry', 'reset'))
    report = dict(advance=advance, warning_hits=catches, retention=retention, routing=results)
    return report, dict(batches=traces, warnings=flags, local=choices)


if __name__ == '__main__':
    start = perf_counter_ns()
    report, traces = study()
    elapsed = perf_counter_ns() - start
    folder = Path(sys.argv[1])
    folder.mkdir()
    (folder/'traces.json').write_bytes(pack(traces))
    (folder/'report.json').write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    print('Python', sys.version.split()[0], 'numpy', np.__version__, 'replay ns', elapsed)
    print('advance', report['advance'], 'hits', report['warning_hits'])
    for section in ('retention', 'routing'):
        for key, nums in report[section].items():
            print(key, {k:v for k,v in nums.items() if k not in ('job_net', 'groups')})
