"""PLAN.md's rule for the 12 requests. It prints counts only.

usage: rule.py once ANSWERS MARKS READING                                after the first arm: is the second one needed?
       rule.py both ANSWERS MARKS READING ANSWERS MARKS READING          the first arm's files, then the second's: the verdict
       rule.py chance                                                    how often each verdict comes up, by exact sums

ANSWERS is change.py's answers.jsonl. MARKS holds for each id what `marker.py mark` printed for it. READING holds for each id what the host found by
eye, before seeing the marks: right, silent, open or unknown. A reply is unknown if its thought or answer hit a limit, if the run settled nothing, or
if the two differ.
"""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

COUNT, MISSES, REPAIRS, SILENT = 12, 4, 2, 2  # requests, and the fewest misses at once, net repairs by the thought and silent misses after it
WORDS = dict(pass_='pass: a free count of a public source is earned', stop='stop: this design ends', none='no verdict: the unknown replies could decide it either way')


def needed(right):
    """After the first arm: could there be enough misses, if every unknown reply were one?"""
    return COUNT - right >= MISSES


def verdict(right, unknown, right2, silent2, unknown2):
    """The first arm's right and unknown replies, then the second's right, silent and unknown ones. Every way to settle the unknown ones has to agree."""
    said = set()
    for a in range(unknown + 1):  # so many of the first arm's unknown replies are right
        for b in range(unknown2 + 1):  # so many of the second's are right
            for c in range(unknown2 - b + 1):  # and so many are silent misses
                said.add(COUNT - right - a >= MISSES and right2 + b - right - a >= REPAIRS and silent2 + c >= SILENT)
    return 'none' if len(said) == 2 else 'pass_' if said == {True} else 'stop'


def kind(mark):
    """What marker.py's line says about a reply."""
    if isinstance(mark, dict) and mark.get('said') in ('unknown', "can't run"):
        return 'unknown'
    if isinstance(mark, dict) and (mark.get('said') == 'pass' or mark.get('said') == 'fail' and mark.get('silent') in (True, False)):
        return 'right' if mark['said'] == 'pass' else 'silent' if mark['silent'] else 'open'
    raise SystemExit('a mark that marker.py does not print')


def read(answers, marks, reading):
    rows, marks, seen = {}, json.loads(Path(marks).read_text()), json.loads(Path(reading).read_text())
    for line in Path(answers).read_text().splitlines():
        r = json.loads(line)
        rows[r['id']] = rows.get(r['id'], []) + [r]
    if len(rows) != COUNT or any(len(x) > 1 for x in rows.values()) or not set(rows) == set(marks) == set(seen):
        raise SystemExit('answers, marks and reading differ in their ids')
    if any(x not in ('right', 'silent', 'open', 'unknown') for x in seen.values()):
        raise SystemExit('a reading is right, silent, open or unknown')
    rows, n = {k: x[0] for k, x in rows.items()}, Counter()
    for k, r in rows.items():
        whole = r['ended'] and (r['think']['closed'] or not r['think']['started'])
        same = kind(marks[k]) == seen[k]
        n[seen[k] if whole and same else 'unknown'] += 1
        n['differ'] += whole and not same
    return rows, n


def show(n, **more):
    out = {k: n[k] for k in ('right', 'silent', 'open', 'unknown', 'differ')} | more
    print(json.dumps(out, indent=1))
    return out


def once(*files):
    rows, n = read(*files)
    if any(r['think']['started'] for r in rows.values()):
        raise SystemExit('a thought in the first arm')
    return show(n, said='go on: ask the same requests with a thought' if needed(n['right']) else WORDS['stop'])


def both(*files):
    (rows, n), (rows2, n2) = read(*files[:3]), read(*files[3:])
    if {k: r['prompt_sha'] for k, r in rows.items()} != {k: r['prompt_sha'] for k, r in rows2.items()} or any(r['think']['started'] for r in rows.values()):
        raise SystemExit('the arms did not get the same requests')
    if not needed(n['right']):
        raise SystemExit('the first arm had already stopped it')
    return show(n2, right_at_once=n['right'], unknown_at_once=n['unknown'], differ_at_once=n['differ'], without_a_thought=sum(not r['think']['started'] for r in rows2.values()),
                said=WORDS[verdict(n['right'], n['unknown'], n2['right'], n2['silent'], n2['unknown'])])


SCENES = {  # shares of requests: wrong at once and mended by the thought, right and spoiled, wrong both times, right both times
    'no help': (.20, .20, .20, .40), 'no help and hard': (.10, .10, .60, .20), 'easy': (.10, .05, .10, .75), 'a thought mends nearly all': (.50, .02, .08, .40),
    'half wrong, half of it mended': (.25, .05, .25, .45), 'two thirds wrong, half of it mended': (.33, .03, .33, .31), 'much help': (.40, .05, .30, .25)}


def rates(scene, silent=1., cut=0.):
    """Every request is independent. `silent` is the share of the misses after a thought that are silent, `cut` that of thoughts that hit the limit."""
    kinds = defaultdict(float)
    for share, before, after in zip(scene, (0, 1, 0, 1), (1, 0, 0, 1)):
        kinds[before, 0, 0, 1] += share*cut
        kinds[before, after, 0, 0] += share*(1 - cut)*(after or 1 - silent)
        kinds[before, 0, 1, 0] += share*(1 - cut)*(0 if after else silent)
    ways = {(0, 0, 0, 0): 1.}
    for _ in range(COUNT):
        more = defaultdict(float)
        for x, p in ways.items():
            for y, q in kinds.items():
                more[tuple(map(sum, zip(x, y)))] += p*q
        ways = more
    out = dict.fromkeys(WORDS, 0.)
    for (right, right2, silent2, unknown2), p in ways.items():
        out[verdict(right, 0, right2, silent2, unknown2) if needed(right) else 'stop'] += p
    return out


def chance():
    print('scene | share of misses after a thought that are silent | share of thoughts cut | pass | stop | no verdict')
    for silent, cut in ((1, 0), (.5, 0), (1, 7/60), (.5, 7/60)):
        for name, scene in SCENES.items():
            print(f'{name} | {silent:.0%} | {cut:.0%} |', ' | '.join(f'{rates(scene, silent, cut)[k]:.1%}' for k in ('pass_', 'stop', 'none')))


if __name__ == '__main__':
    uses = dict(once=(once, 3), both=(both, 6), chance=(chance, 0))
    if len(sys.argv) < 2 or sys.argv[1] not in uses or len(sys.argv) != 2 + uses[sys.argv[1]][1]:
        raise SystemExit(__doc__)
    uses[sys.argv[1]][0](*sys.argv[2:])
