"""Draws the questions of PLAN.md and looks up three solved repairs for each. usage: build.py OUT [--tune]

A question is one broken version of one helper from ../logic_bank. Its helper gives no example to anybody. The examples come from the helpers that
are left there and from ../repairs. The lookup sees what a server has: the task's words and the broken code. It never sees the answer.
"""
from collections import Counter
import difflib
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
SEED, BLOCK, BLOCKS, PRACTICE, SHOW, LONGEST = 'wgsl-prompts-1', 32, 2, 8, 3, 1100  # LONGEST: characters in one example, so that three leave room
lines = lambda p: [json.loads(x) for x in p.read_text().splitlines()]
rank = lambda s: sha256(f'{SEED} {s}'.encode()).hexdigest()
helper = lambda r: r['case'].rsplit('-', 1)[0]


def features(r, spec=True, code=True):
    """The task's words with their pairs, and runs of three pieces of code in which the helper's own names are blanked."""
    out = set()
    if spec:
        words = ['^', *re.findall(r'[a-z]+|\d+', r['spec'].lower()), '$']
        out |= {('w', w) for w in words[1:-1]} | {('w', *p) for p in zip(words, words[1:])}
    if code:
        own = set(re.findall(r'(?:fn|let|var|const)\s+(\w+)', r['code'])) | set(re.findall(r'(\w+)\s*:', r['code']))
        parts = ['_' if p in own else p for p in re.findall(r'\w+|[^\s\w]', r['code'])]
        out |= {('c', *p) for p in zip(parts, parts[1:], parts[2:])}
    return out


class Lookup:
    def __init__(self, rows, **kind):
        self.kind, self.rows = kind, [(r, features(r, **kind)) for r in rows]
        spread = Counter(x for _, has in self.rows for x in has)
        self.rare = {x: math.log(len(rows)/n)**2 for x, n in spread.items()}
        self.size = [math.sqrt(math.fsum(sorted(self.rare[x] for x in has))) or 1. for _, has in self.rows]

    def closest(self, r, count=SHOW):
        """The closest repairs of `count` different helpers, never the question's own. The closest stands last, next to the question."""
        has, found = features(r, **self.kind) & self.rare.keys(), []
        score = lambda n: math.fsum(sorted(self.rare[x] for x in has & self.rows[n][1]))/self.size[n]
        for n in sorted(range(len(self.rows)), key=lambda n: (-score(n), n)):
            x = self.rows[n][0]
            if helper(x) not in {helper(r), *map(helper, found)}:
                found.append(x)
            if len(found) == count:
                return found[::-1]


def thought(r):
    """A sentence or two that name the fault: the bank's label, and the lines that differ if they are few."""
    a, b = ([x.strip() for x in s.split('\n')] for s in (r['code'], r['answer']))
    gone, new = [], []
    said = []
    for kind, i, j, k, l in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if kind == 'replace' and j - i == l - k:
            said += [f'`{x}` should be `{y}`.' for x, y in zip(a[i:j], b[k:l])]
        elif kind != 'equal':
            gone, new = gone + a[i:j], new + b[k:l]
    said += [f'`{x}` stands in the wrong place.' for x in gone if x in new]
    said += [f'`{x}` must go.' for x in gone if x not in new] + [f'`{x}` is missing.' for x in new if x not in gone]
    label = f"The fault is: {r['how']}." if type(r['how']) is str else 'One thing is wrong.' if len(said) == 1 else 'More than one thing is wrong.'
    return ' '.join([label, *said]) if len(said) <= 3 and len(' '.join(said)) <= 220 else label + ' I write it again.'


def drawn():
    bank, old = lines(HERE.parent/'logic_bank'/'fit.jsonl'), lines(HERE.parent/'repairs'/'fit.jsonl')
    names = sorted({helper(r) for r in bank if r['compiles']}, key=rank)
    asked = [min((r for r in bank if helper(r) == n and r['compiles']), key=lambda r: rank(r['case'])) for n in names[:BLOCK*BLOCKS + PRACTICE]]
    taken = {helper(r) for r in asked[:BLOCK*BLOCKS]}
    pool = [r for r in [*bank, *old] if r['compiles'] and helper(r) not in taken and len(r['spec']) + len(r['code']) + len(r['answer']) + len(thought(r)) <= LONGEST]
    return asked, pool


def main():
    asked, pool = drawn()
    if '--tune' in sys.argv:  # on the pool alone, whose own labels say which fault it is
        mine = [r for r in pool if type(r['how']) is str]
        for kind in (dict(code=False), dict(spec=False), dict()):
            look = Lookup(pool, **kind)
            print(kind, len(mine), 'share with the same fault among the three:', round(sum(r['how'] in [x['how'] for x in look.closest(r)] for r in mine)/len(mine), 3))
        many = Counter(r['how'] for r in mine)
        print('by chance about', round(sum(n/len(mine)*(1 - (1 - n/len(pool))**3) for n in many.values()), 3))
        return
    out, look = Path(sys.argv[1]), Lookup(pool)
    out.mkdir(exist_ok=True)
    row = lambda r: dict(id=r['case'], spec=r['spec'], code=r['code'], shown=[dict(spec=x['spec'], code=x['code'], answer=x['answer'], thought=thought(x)) for x in look.closest(r)])
    parts = {f'block{b + 1}.jsonl': asked[b*BLOCK:(b + 1)*BLOCK] for b in range(BLOCKS)} | {'practice.jsonl': asked[BLOCK*BLOCKS:]}
    for name, rows in parts.items():
        text = ''.join(json.dumps(row(r)) + '\n' for r in rows)
        (out/name).write_text(text)
        print(sha256(text.encode()).hexdigest(), '', name)


if __name__ == '__main__':
    main()
