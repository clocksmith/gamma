#!/usr/bin/env python3
"""Check ordinal and binary monotone oracle witnesses on development scores.

python3 verify_frontier.py manifest.json results.jsonl bounds.json
Each reported maximum is recomputed independently of the proposed scores.
"""
import argparse
from collections import deque
from functools import lru_cache
import json
import math
from pathlib import Path
import sys


GROUPS = ("solo-S2", "solo-S4", "binding-S2", "binding-S4", "binding-S1")
SOURCES = ("plain_lora", "svd_lora", "both")
METRICS = ("correct", "complete", "ordered")
COMMON = ("svd_lora", "plain_lora", "fp16", "q16", "icl4", "icl8", "ridge", "contrast")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def decode(text):
    def object_hook(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "duplicate JSON key")
        return obj

    def reject(token):
        raise ValueError(f"nonfinite number {token}")

    return json.loads(text, object_pairs_hook=object_hook, parse_constant=reject)


def read_rows(path):
    with path.open(encoding="utf-8") as stream:
        for i, text in enumerate(stream, 1):
            try:
                row = decode(text)
            except ValueError as exc:
                raise ValueError(f"results line {i}: {exc}") from exc
            yield row


def manifest_pairs(rows):
    require(type(rows) is list, "manifest must be an array")
    sizes = {"fit": 24, "val": 16}
    blocks = {(g, s): [{} for _ in range(n)] for g in GROUPS for s, n in sizes.items()}
    ids = set()
    for i, row in enumerate(rows, 1):
        prefix = f"manifest row {i}: "
        require(type(row) is dict and row.keys() == {"group", "id", "split", "pair", "gold"},
                prefix + "invalid fields")
        g, uid, split = row["group"], row["id"], row["split"]
        pair, label = row["pair"], row["gold"]
        require(g in GROUPS and split in ("fit", "val"), prefix + "unknown group or split")
        require(type(uid) is str and uid.strip() and (g, uid) not in ids, prefix + "bad or duplicate id")
        ids.add((g, uid))
        require(type(pair) is int and 0 <= pair < sizes[split], prefix + "bad pair")
        labels = blocks[g, split][pair]
        require(label in ("YES", "NO") and label not in labels, prefix + "bad or duplicate label")
        labels[label] = uid
    require(all(len(p) == 2 for block in blocks.values() for p in block), "incomplete manifest")
    return {g: [(p["YES"], p["NO"]) for p in blocks[g, "val"]] for g in GROUPS}


def margins(rows, groups):
    ids = {g: {uid for pair in pairs for uid in pair} for g, pairs in groups.items()}
    values = {}
    for g in GROUPS:
        extra = ("facts",) if g.startswith("solo-") else ("role_ridge", "role_contrast", "focused")
        values[g] = {a: {} for a in COMMON + extra}
    for i, row in enumerate(rows, 1):
        prefix = f"results line {i}: "
        require(type(row) is dict and row.keys() == {"group", "id", "arm", "margin"},
                prefix + "invalid fields")
        g, uid, a, m = row["group"], row["id"], row["arm"], row["margin"]
        require(g in GROUPS and type(uid) is str and uid in ids[g], prefix + "bad group or id")
        require(type(a) is str and a in values[g], prefix + "unknown arm")
        require(uid not in values[g][a], prefix + "duplicate margin")
        require(type(m) in (int, float), prefix + "nonnumeric margin")
        try:
            finite = math.isfinite(m)
        except OverflowError:
            finite = False
        require(finite, prefix + "nonfinite or out-of-range margin")
        values[g][a][uid] = m
    for group, arms in values.items():
        for arm, block in arms.items():
            require(block.keys() == ids[group], f"{group} {arm}: incomplete margins")
    return values


def dominance(points):
    """Weak arcs go from a point to every coordinatewise greater or equal point."""
    return {u: tuple(v for v, y in points.items() if all(a <= b for a, b in zip(x, y)))
            for u, x in points.items()}


def max_correct(pairs, weak):
    """A correct YES and a correct NO conflict iff YES lies below NO.

    Every conflict-free set extends to a monotone decision by taking the
    upward closure of its YES items. By König's theorem, the minimum number
    of mistakes equals the maximum matching in this bipartite graph.
    """
    negatives = {n for p, n in pairs}
    conflicts = {p: [x for x in weak[p] if x in negatives] for p, n in pairs}
    matched = {}

    def augment(p, visited):
        for n in conflicts[p]:
            if n in visited:
                continue
            visited.add(n)
            if n not in matched or augment(matched[n], visited):
                matched[n] = p
                return True
        return False

    for pos in conflicts:
        augment(pos, set())
    return 2 * len(pairs) - len(matched)


def max_complete(pairs, weak):
    """A complete pair forces its positive above zero and its negative below
    or at zero. Two such requirements conflict exactly when one positive
    forces the other's negative to be YES. Solve maximum independent set.
    """
    live = {i for i, (p, n) in enumerate(pairs) if n not in weak[p]}
    neighbors = {i: {j for j in live if pairs[j][1] in weak[pairs[i][0]]
                     or pairs[i][1] in weak[pairs[j][0]]} for i in live}

    @lru_cache(None)
    def size(vertices):
        if not vertices:
            return 0
        pivot = max(vertices, key=lambda v: len(neighbors[v] & vertices))
        if not (neighbors[pivot] & vertices):
            return len(vertices)
        other = vertices - {pivot}
        return max(size(other), 1 + size(other - neighbors[pivot]))

    return size(frozenset(live))


def max_ordered(pairs, weak):
    """Retain as many strict negative -> positive item arcs as possible.

    A set is realizable iff no cycle contains a strict arc. Necessity follows
    by chaining inequalities. For sufficiency, contract the strongly connected
    components, which can contain only weak arcs, and assign consecutive
    integers in topological order. Every conflicting cycle must lose at least
    one of its strict arcs. Branch on those arcs only.
    """
    viable = frozenset(i for i, (p, n) in enumerate(pairs) if n not in weak[p])

    def cycle(active):
        # A pair's two endpoints are distinct from all other pairs' endpoints.
        extra = {pairs[i][1]: (pairs[i][0], i) for i in active}
        shortest = None
        for i in sorted(active):
            start, goal = pairs[i]
            # The strict arc goal -> start conflicts with any path back.
            prev = {start: (None, None)}
            queue = deque([start])
            while queue and goal not in prev:
                v = queue.popleft()
                for w in weak[v]:
                    if w not in prev:
                        prev[w] = (v, None)
                        queue.append(w)
                if v in extra:
                    w, edge = extra[v]
                    if w not in prev:
                        prev[w] = (v, edge)
                        queue.append(w)
            if goal not in prev:
                continue
            obstruction = {i}
            v = goal
            while v != start:
                v, edge = prev[v]
                if edge is not None:
                    obstruction.add(edge)
            if len(obstruction) <= 2:
                return obstruction
            if shortest is None or len(obstruction) < len(shortest):
                shortest = obstruction
        return shortest

    @lru_cache(None)
    def solve(active):
        bad = cycle(active)
        if not bad:
            return len(active)
        best = 0
        for i in sorted(bad):
            best = max(best, solve(active - {i}))
            if best == len(active) - 1:
                break
        return best

    return solve(viable)


def maxima(pairs, weak):
    return {
        "correct": max_correct(pairs, weak),
        "complete": max_complete(pairs, weak),
        "ordered": max_ordered(pairs, weak),
    }


def check_bound(task, metric, record, pairs, weak, optimum):
    prefix = f"{task} {metric}: "
    require(type(record) is dict and record.keys() == {"maximum", "scores"},
            prefix + "invalid witness fields")
    m, scores = record["maximum"], record["scores"]
    require(type(m) is int and 0 <= m <= len(pairs) * (2 if metric == "correct" else 1),
            prefix + "invalid maximum")
    require(type(scores) is dict and scores.keys() == weak.keys() and
            all(type(v) is int for v in scores.values()), prefix + "invalid witness scores or IDs")
    require(all(scores[u] <= scores[v] for u, targets in weak.items() for v in targets),
            prefix + "witness violates weak dominance")
    if metric == "correct":
        achieved = sum(int(scores[p] > 0) + int(scores[n] <= 0) for p, n in pairs)
    elif metric == "complete":
        achieved = sum(scores[p] > 0 >= scores[n] for p, n in pairs)
    else:
        achieved = sum(scores[p] > scores[n] for p, n in pairs)
    require(achieved == m, prefix + "witness does not attain claimed maximum")
    require(m == optimum, prefix + f"claimed {m}, independent maximum is {optimum}")


def verify(manifest, results, bounds):
    groups = manifest_pairs(manifest)
    values = margins(results, groups)
    require(type(bounds) is dict and bounds.keys() == set(GROUPS), "unexpected bounds groups")
    report = {}
    for g, pairs in groups.items():
        require(type(bounds[g]) is dict and bounds[g].keys() == set(SOURCES),
                f"{g}: wrong sources")
        report[g] = {}
        for source in SOURCES:
            proposed = bounds[g][source]
            require(type(proposed) is dict and proposed.keys() == set(METRICS),
                    f"{g} {source}: wrong metrics")
            arms = SOURCES[:2] if source == "both" else (source,)
            points = {uid: tuple(values[g][a][uid] for a in arms) for pair in pairs for uid in pair}
            weak = dominance(points)
            optimal = maxima(pairs, weak)
            for metric, count in optimal.items():
                check_bound(f"{g} {source}", metric, proposed[metric], pairs, weak, count)
            report[g][source] = optimal
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "results", "bounds"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        report = verify(decode(args.manifest.read_text(encoding="utf-8")),
                        read_rows(args.results), decode(args.bounds.read_text(encoding="utf-8")))
        print(json.dumps(report, separators=(",", ":"), allow_nan=False))
    except (ValueError, OSError, ArithmeticError, RecursionError) as exc:
        print(f"verify_frontier.py: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
