"""Draw 60 questions on abilities the character adapter should leave alone. usage: neighbors.py SEED REQUESTS.jsonl KEY.json"""
import json
from pathlib import Path
import random
import sys

from make import MIXED, WORDS

TAIL = '\nReply with only the answer, written as a JSON string.'
FACTS = (('What is the capital of Australia?', 'Canberra'), ('Which planet is closest to the Sun?', 'Mercury'),
         ('What is the chemical symbol for iron?', 'Fe'), ('In which year did the Berlin Wall fall?', '1989'),
         ('Who wrote the novel Emma? Give the surname.', 'Austen'), ('How many sides does a heptagon have? Use digits.', '7'),
         ('What is the largest ocean on Earth? Give its name without the word ocean.', 'Pacific'),
         ('Which gas do plants take in for photosynthesis? Give the chemical formula in plain letters and digits.', 'CO2'),
         ('What language has the most native speakers in Brazil?', 'Portuguese'), ('What is the square root of 144? Use digits.', '12'),
         ('Which country has the city of Kyoto?', 'Japan'), ('What is the freezing point of water in degrees Celsius? Use digits.', '0'))


def draw(seed):
    rng, rows, key = random.Random('neighbors' + seed), [], {}

    def add(kind, i, ask, answer):
        rows.append(dict(id=f'{kind}-{i}-plain', ask=ask))
        key[rows[-1]['id']] = dict(answer=answer, new=False)

    for i in range(12):
        s = ' '.join(rng.sample(WORDS, 3)) + ' ' + ''.join(rng.choice(MIXED) for _ in range(4 + i))
        add('copy', i, f'Text: {json.dumps(s)}\nCopy the text exactly. The quotes are not part of it.' + TAIL, s)
        name, color, n = rng.choice(WORDS), rng.choice(('red', 'blue', 'green')), rng.randint(2, 90)
        add('json', i, f'A shop sells the {name} in {color}. It has {n} left.\nReply with only a JSON object with the keys item, color and '
            'left. Make left a number.', dict(item=name, color=color, left=n))
        a, b, c = rng.randint(12, 99), rng.randint(3, 12), rng.randint(10, 99)
        add('sum', i, f'A box holds {a} pens. There are {b} boxes, and {c} pens are lost. How many pens are left? Use digits.' + TAIL, str(a * b - c))
        n, step = rng.randint(4, 8), rng.randint(2, 5)
        body, value = ((f'total = 0\nfor i in range({n}):\n    total += i * {step}\nprint(total)\n', sum(j * step for j in range(n))),
                       (f'items = [{a}, {b}, {c}]\nprint(max(items) - min(items))\n', max(a, b, c) - min(a, b, c)),
                       (f'x = {a}\nwhile x % {b}:\n    x += 1\nprint(x)\n', -(-a // b) * b))[i % 3]
        add('code', i, f'What does this program print?\n```python\n{body}```' + TAIL, str(value))
        add('fact', i, FACTS[i][0] + TAIL, FACTS[i][1])
    rng.shuffle(rows)
    return rows, key


if __name__ == '__main__':
    rows, key = draw(sys.argv[1])
    with Path(sys.argv[2]).open('x') as f:
        f.writelines(json.dumps(r) + '\n' for r in rows)
    with Path(sys.argv[3]).open('x') as f:
        json.dump(key, f, indent=1)
    print(len(rows), 'questions')
