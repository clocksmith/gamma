"""Draw 240 string questions: 12 operations x 4 lengths x 5 kinds of text. usage: make.py SEED REQUESTS.jsonl KEY.json

The operations and the grid come from agent B's reply in loop g4-loop-3. The seed stays private until the answers are locked.
"""
from collections import Counter
import json
from pathlib import Path
import random
import sys

LENGTHS = (5, 11, 23, 47)
KINDS = ('words', 'lower', 'mixed', 'runs', 'spaces')
WORDS = ('river stone lamp cotton bottle willow pepper garden letter summer ribbon kitten marble tunnel coffee butter window silver '
         'puzzle rabbit hammer ladder pillow copper meadow saddle').split()
LOWER = 'abcdefghijklmnopqrstuvwxyz'
MIXED = LOWER + LOWER.upper() + '0123456789'


def after(s, c):
    return ''.join(b for a, b in zip(s, s[1:]) if a == c)


def once(s):
    n = Counter(s)
    return ''.join(x for x in s if n[x] == 1)


def second(s):
    return ''.join(x for i, x in enumerate(s) if s[:i].count(x) == 1)


def triples(s):
    return ''.join(s[i:i + 3][::-1] if len(s[i:i + 3]) == 3 else s[i:i + 3] for i in range(0, len(s), 3))


# name: (new to the adapter's card, request, answer from text, character and position)
OPS = {
    'reverse': (False, 'Write the text backwards.', lambda s, c, k: s[::-1]),
    'count': (False, 'Count how many times the character {c} occurs.', lambda s, c, k: str(s.count(c))),
    'pick': (False, 'Give the character at position {k}.', lambda s, c, k: s[k - 1]),
    'find': (False, 'Give the position of the first {c}, or 0 if it does not occur.', lambda s, c, k: str(s.find(c) + 1)),
    'distinct': (False, 'Count how many different characters occur.', lambda s, c, k: str(len(set(s)))),
    'hyphens': (False, 'Put one hyphen between every two neighboring characters.', lambda s, c, k: '-'.join(s)),
    'once': (True, 'Keep only the characters that occur exactly once, in their original order.', lambda s, c, k: once(s)),
    'second': (True, 'For each character that occurs at least twice, keep only its second occurrence. Keep the original order.',
               lambda s, c, k: second(s)),
    'triples': (True, 'Split the text into groups of three from the start and reverse each group. Leave a shorter last group as it is.',
                lambda s, c, k: triples(s)),
    'odd_even': (True, 'Write the characters at odd positions, then the characters at even positions.', lambda s, c, k: s[::2] + s[1::2]),
    'drop_like': (True, 'Remove every occurrence of the character that stands at position {k}, including that one.',
                  lambda s, c, k: s.replace(s[k - 1], '')),
    'after': (True, 'For every {c} in the text, write the character right after it, in order. Skip a {c} at the very end.',
              lambda s, c, k: after(s, c)),
}
ASK = ('Text: {text}\n{task}\nThe text is written as a JSON string; the quotes are not part of it. Upper and lower case differ, spaces are '
       'characters, and positions start at 1.\nReply with only the answer, written as a JSON string.')


def text(rng, kind, n):
    if kind == 'lower':
        return ''.join(rng.choice(LOWER) for _ in range(n))
    if kind == 'mixed':
        return ''.join(rng.choice(MIXED) for _ in range(n))
    if kind == 'runs':
        s = ''
        while len(s) < n:
            s += rng.choice([x for x in 'abcdeXY7' if not s.endswith(x)]) * rng.randint(1, 4)
        return s[:n]
    s = ('' if kind == 'words' else ' ' * rng.randint(0, 2))
    while len(s) < n:
        s += rng.choice(WORDS) + ('' if kind == 'words' else ' ' * rng.choice((1, 1, 2)))
    return s[:n]


def draw(seed):
    rng, rows, key, seen = random.Random(seed), [], {}, set()
    for number, (op, (new, task, answer)) in enumerate(OPS.items()):
        for i, n in enumerate(LENGTHS):
            for j, kind in enumerate(KINDS):
                s = text(rng, kind, n)
                while s in seen:
                    s = text(rng, kind, n)
                seen.add(s)
                # One question in five asks about a character that is not there; the rest lean to repeated ones.
                absent = (i + j + number) % 5 == 0
                often = [x for x in s if s.count(x) > 1] or list(s)
                c = rng.choice([x for x in MIXED if x not in s]) if absent else rng.choice(often)
                k = rng.randint(1, n)
                rid = f'{op}-{n}-{kind}'
                rows.append(dict(id=rid, ask=ASK.format(text=json.dumps(s), task=task.format(c=json.dumps(c), k=k))))
                key[rid] = dict(answer=answer(s, c, k), new=new)
    order = list(range(len(rows)))
    rng.shuffle(order)
    return [rows[i] for i in order], key


if __name__ == '__main__':
    rows, key = draw(sys.argv[1])
    with Path(sys.argv[2]).open('x') as f:
        f.writelines(json.dumps(r) + '\n' for r in rows)
    with Path(sys.argv[3]).open('x') as f:
        json.dump(key, f, indent=1)
    print(len(rows), 'questions,', sum(v['answer'] == '' for v in key.values()), 'with an empty answer')
