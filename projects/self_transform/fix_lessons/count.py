"""Count which public bug fixes could teach a later one. Inkling is not asked, and no code of the set is run.

Usage: python3 count.py filtered-0000.parquet [labels.tsv]
Needs pyarrow. The file is the "filtered" split of nebius/SWE-rebench (CC BY 4.0).
"""
import collections
import hashlib
import math
import random
import re
import statistics
import sys

COLUMNS = ['repo', 'created_at', 'patch', 'problem_statement', 'FAIL_TO_FAIL', 'PASS_TO_FAIL', 'instance_id']
SEED, FIRST_LOOK, DRAWN = 20261229, 20, 60


def changed(patch):
    return [l for l in patch.split('\n') if re.match(r'[+-](?![+-]{2} )', l)]


def kept(rows):
    """Small fixes in one place of one Python file, judged from the diff alone."""
    steps, out = collections.Counter(), []
    for r in rows:
        steps['all'] += 1
        files = re.findall(r'^diff --git a/(\S+) b/', r['patch'], re.M)
        heads = re.findall(r'^@@ -\d+(?:,\d+)? \+\d+(?:,\d+)? @@ ?(.*)$', r['patch'], re.M)
        lines = changed(r['patch'])
        tests = (
            ('one Python file', len(files) == 1 and files[0].endswith('.py')),
            ('no def or class line added or removed', not any(re.match(r'[+-]\s*(async )?(def|class) ', l) for l in lines)),
            ('at most three hunks, all under one heading', len(heads) <= 3 and len(set(heads)) == 1),
            ('at most 20 changed lines', len(lines) <= 20),
            ('request of at most 4,000 characters', len(r['problem_statement']) <= 4000),
            ('no listed test fails after the true fix', not r['FAIL_TO_FAIL'] and not r['PASS_TO_FAIL']),
        )
        for name, ok in tests:
            if not ok:
                break
            steps[name] += 1
        else:
            out.append((r['repo'], r['created_at'], files[0], r['instance_id']))
    return steps, sorted(out, key=lambda x: x[1])


def same_file_pairs(fixes):
    last, pairs = {}, []
    for repo, _, path, name in fixes:
        if (repo, path) in last:
            pairs.append((last[repo, path], name))
        last[repo, path] = name
    random.Random(SEED).shuffle(pairs)
    return pairs


def in_reach(pool):
    """Of the 90 locked tasks in a 60/30/90 split by date: how many have a fix of the same file among the 60."""
    bank = {(x[0], x[2]) for x in pool[:60]}
    return sum((x[0], x[2]) in bank for x in pool[90:180]), len(pool[90:180])


def tail(big, marked, n, seen):
    return sum(math.comb(marked, k) * math.comb(big - marked, n - k)
               for k in range(max(0, n - big + marked), min(seen, marked, n) + 1)) / math.comb(big, n)


def main():
    import pyarrow.parquet as pq
    data = open(sys.argv[1], 'rb').read()
    print('sha256 of the set', hashlib.sha256(data).hexdigest())
    steps, fixes = kept(pq.read_table(sys.argv[1], columns=COLUMNS).to_pylist())
    for name, n in steps.items():
        print(f'{n:6d}  {name}')
    pairs = same_file_pairs(fixes)
    print(f'{len(pairs):6d}  with an earlier kept fix in the same file')
    sizes = collections.Counter(x[0] for x in fixes)
    for n in (6, 12):
        names = {r for r, _ in sizes.most_common(n)}
        print(f'{n} largest repositories: %d of %d locked tasks in reach' % in_reach([x for x in fixes if x[0] in names]))
    reach = [in_reach(fixes[s:s + 180])[0] for s in range(len(fixes) - 179)]
    print(f'all {len(reach)} windows of 180 fixes in a row, all repositories: median', statistics.median(reach), 'most', max(reach), 'of 90')
    if len(sys.argv) > 2:
        rows = [l.rstrip('\n').split('\t') for l in open(sys.argv[2])][1:]
        assert [tuple(r[:2]) for r in rows] == pairs[FIRST_LOOK:FIRST_LOOK + DRAWN], 'not the drawn pairs'
        rows = [r for r in rows if r[2:] != ['DUP', 'DUP']]
        labelled = sum('TEACH' in r[2:] for r in rows)
        teach = sum(r[2:] != ['NONE', 'NONE'] for r in rows)  # credits a DUP/NONE split
        n, rest = len(rows), len(pairs) - FIRST_LOOK - DRAWN
        worst = max(tail(N, math.ceil(N / 4), n, teach) for N in range(n, n + rest + 1))
        print(f'TEACH by either reader: {labelled} of {n}; with disputed duplicates credited: {teach};',
              f'chance of so few if a quarter teach: at most {worst:.6f};',
              'STOP' if worst <= .05 else 'no stop')


if __name__ == '__main__':
    main()
