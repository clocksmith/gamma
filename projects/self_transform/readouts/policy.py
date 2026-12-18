"""Train, request, and act in separate processes. No evaluation key is used."""
import argparse
import json
import math
from pathlib import Path

import numpy as np

from common import check, order, write

ARMS = ('A', 'B', 'C', 'D', 'E', 'F0', 'FB', 'FC', 'FD', 'FE')
READS = ('0', 'B', 'C', 'D', 'E')


def read_rows(path, ids):
    rows = list(map(json.loads, path.read_text().splitlines()))
    check([row['id'] for row in rows] == ids, 'wrong row order')
    return rows


def expectation(gap):
    check(math.isfinite(gap), 'nonfinite gap')
    return math.tanh(gap*.5)


def divergence(gaps):
    def entropy(p):
        return -sum(u*math.log(u) for u in (p, 1-p) if u > 0)
    check(len(gaps) == 3, 'need three passes')
    ps = [(1+expectation(g))*.5 for g in gaps]
    return max(0., entropy(sum(ps)/3) - sum(map(entropy, ps))/3)


def features(row, arm):
    u = expectation(row['gap'])
    sign = 1. if row['gap'] > 0 else -1.
    values = [u, abs(u), sign]
    if arm != '0':
        values.extend([sign*expectation(g) for g in row[arm]])
        values.append(divergence(row[arm]))
    return values


def fit(x, y):
    check(len(x) == len(y) and len(y), 'missing training cases')
    x, y = np.asarray(x, dtype=np.float64), np.asarray(y, dtype=np.float64)
    mean, scale = x.mean(0), np.maximum(x.std(0), .001)
    z = (x-mean)/scale
    slope = np.linalg.solve(z.T@z + 2*np.eye(z.shape[1]), z.T@(y-y.mean())) / scale
    return [round(float(v), 12) for v in [y.mean() - mean@slope, *slope]]


def apply(w, values):
    return w[0] + sum(a*b for a, b in zip(w[1:], values, strict=True))


def checked_peer(peer):
    no, yes = peer['pair']
    check(all(0 <= x <= 1 for x in (no, yes)) and abs(no+yes-1) < .00001, 'helper pair')
    check(yes/(no+yes) == peer['yes'] and int(yes > no) == peer['vote'], 'helper vote')
    return abs(2*peer['yes'] - 1)


def train(rows, peers, truth, n):
    # Rows 0..n-1 only calibrated the local rival and trained the two lenses.
    check([r['id'] for r in rows] == [p['id'] for p in peers] and
          {r['id'] for r in rows} == set(truth) and len(rows) == len(truth), 'mismatched records')
    check(set(truth.values()) <= {'Yes', 'No'}, 'invalid label')
    target = [int(truth[r['id']] == 'Yes') for r in rows]
    local = [int(r['gap'] > 0) for r in rows]
    cal = fit([[expectation(r['gap'])] for r in rows[:n]], [2*y-1 for y in target[:n]])
    # The peer is available for every teaching case, even the ones the old policy would skip.
    confidence = [checked_peer(p) for p in peers]
    benefit = [int(p['vote'] == y) - int(a == y) for a, p, y in zip(local, peers, target, strict=True)]
    switches = [i for i in range(n, len(rows)) if peers[i]['vote'] != local[i]]
    ask, take = {}, {}
    for k in READS:
        all_x = [features(r, k) for r in rows[n:]]
        ask[k] = fit(all_x, benefit[n:])
        take[k] = (fit([all_x[i-n] + [confidence[i]] for i in switches],
                       [benefit[i] for i in switches]) if switches else None)
    return dict(cal=cal, ask=ask, take=take)


def gate(arm):
    return '0' if arm == 'A' else arm[-1]


def choose(rows, model, width=20):
    check(len(rows) % width == 0 and width % 4 == 0, 'batch')
    plans = []
    for start in range(0, len(rows), width):
        batch = []
        for r in rows[start:start+width]:
            g = r['gap']
            x = {k: features(r, k) for k in READS}
            scores = {'A': -abs(g), **{k: x[k][-1] for k in READS[1:]},
                      **{'F'+k: apply(model['ask'][k], x[k]) for k in READS}}
            batch.append(dict(id=r['id'], gap=g, local=int(g > 0), scores=scores, x=x,
                              calibrated=int(apply(model['cal'], [expectation(g)]) > 0), selected={}))
        for arm in ARMS:
            best = sorted(batch, key=lambda r: (-r['scores'][arm], r['id']))[:width//4]
            seen = {r['id'] for r in best}
            for r in batch:
                r['selected'][arm] = int(r['id'] in seen)
        plans.extend(batch)
    return plans


def adopt(model, plan, reply, k):
    confidence = checked_peer(reply)
    if reply['vote'] == plan['local']:
        return 1
    w = model['take'][k]
    return int(w is not None and apply(w, plan['x'][k] + [confidence]) > 0)


def decide(plans, model, lookup):
    decisions = []
    for p in plans:
        # Each policy observes its own response only. Also replay every gate on A's calls.
        assigned, shared = {}, {}
        for m in ARMS:
            assigned[m] = adopt(model, p, lookup(p['id']), gate(m)) if p['selected'][m] else 0
        if p['selected']['A']:
            shared = {k: adopt(model, p, lookup(p['id']), k) for k in READS}
        row = {k: v for k, v in p.items() if k != 'x'}
        decisions.append(dict(**row, adopt=assigned, common=shared))
    return decisions


def join(decisions, replies):
    # Append the full peer panel only after decisions, for the independent scorer.
    output = []
    for d, r in zip(decisions, replies, strict=True):
        check(d['id'] == r['id'], 'wrong reply')
        checked_peer(r)
        output.append(dict(**d, peer=r['vote']))
    return output


def main():
    p = argparse.ArgumentParser()
    p.add_argument('phase', choices=['train', 'choose', 'decide'])
    p.add_argument('folder', type=Path)
    p.add_argument('model', type=Path)
    p.add_argument('--choices', type=Path)
    p.add_argument('--out', type=Path)
    args = p.parse_args()
    seq = order()
    folder = args.folder
    if args.phase == 'train':
        ids = seq['lens'] + seq['learn']
        rows = read_rows(folder/'teach/local/local.jsonl', ids)
        peers = read_rows(folder/'teach/peer/calls.jsonl', ids)
        truth = json.loads((folder/'teach.json').read_bytes())
        write(args.model, train(rows, peers, truth, len(seq['lens'])))
        return
    model = json.loads(args.model.read_bytes())
    if args.phase == 'choose':
        plans = choose(read_rows(folder/'test/local/local.jsonl', seq['test']), model)
        write(args.choices, plans)
    else:
        plans = json.loads(args.choices.read_bytes())
        check(plans == choose(read_rows(folder/'test/local/local.jsonl', seq['test']), model),
              'changed request list')
        replies = read_rows(folder/'test/peer/calls.jsonl', seq['test'])
        lookup = {r['id']: r for r in replies}
        result = decide(plans, model, lookup.__getitem__)
        write(args.out, join(result, replies))


if __name__ == '__main__':
    main()
