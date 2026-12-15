"""Development only. The public teacher did not write or grade any examples."""
from pathlib import Path
import hashlib
import json
import os
import sys

GRAMMAR = Path(os.environ.get('ST14_GRAMMAR', Path(__file__).resolve().parents[1] /
                              'inkling_warp_v12/languages'))
sys.path.insert(0, str(GRAMMAR))
from semantics import Grammar, GRID, result

FAMILIES = ['two', 'three', 'practical', 'intermediate']
# Each round supplies one of each family. The first round is the four-shot prefix.
FIT = [
    ('bud', 'If a is larger than b, return a times b. Otherwise return b minus 3.',
     'if (a > b) { return a * b; } return b - 3;'),
    ('ranked', 'Return 10 if a is below b, 20 if they agree, and 30 otherwise.',
     'if (a < b) { return 10; } if (a == b) { return 20; } return 30;'),
    ('freedom', 'An order has a items at b cents each. Total cost includes 6 cents shipping unless a is at least 5. Return the total.',
     'if (a >= 5) { return a * b; } return a * b + 6;'),
    ('crown', 'Let total be a plus b. If total exceeds 8 return twice total, otherwise return total.',
     'let total = a + b; if (total > 8) { return 2 * total; } return total;'),
    ('quiet', 'If a equals b, return a minus 4. Otherwise return their sum.',
     'if (a == b) { return a - 4; } return a + b;'),
    ('bound', 'Clamp a to the inclusive interval from 1 to 7, then add b and return the result.',
     'if (a < 1) { return 1 + b; } if (a > 7) { return 7 + b; } return a + b;'),
    ('truck', 'A driver requests a boxes, with only b available. Return the number of boxes still needed, or zero if there are enough.',
     'if (a > b) { return a - b; } return 0;'),
    ('glint', 'Compute the product a times b. Return that product minus 2 if negative, otherwise the product plus 1.',
     'let p = a * b; if (p < 0) { return p - 2; } return p + 1;'),
    ('loft', 'Return b plus 8 when a is at most b and a minus b otherwise.',
     'if (a <= b) { return b + 8; } return a - b;'),
    ('tide', 'Return b if a is negative, twice b if a is zero, and b plus 2 if a is positive.',
     'if (a < 0) { return b; } if (a == 0) { return 2 * b; } return b + 2;'),
    ('canoe', 'A boat can carry b people. A group of a arrives. Return 1 if the whole group fits, and 0 otherwise.',
     'if (a <= b) { return 1; } return 0;'),
    ('period', 'Set gap to a minus b. If gap is less than 3, return its square. Otherwise return gap minus 1.',
     'let gap = a - b; if (gap < 3) { return gap * gap; } return gap - 1;'),
    ('ring', 'Return b times 3 if a and b differ. If they match, return a plus 7.',
     'if (a != b) { return b * 3; } return a + 7;'),
    ('violet', 'Return -3 when b is below 2. For b from 2 through 6 return a. Above that return a times 4.',
     'if (b < 2) { return -3; } if (b <= 6) { return a; } return a * 4;'),
    ('shelf', 'Each of a shelves holds b books. The room has a legal limit of 40 books. Return the smaller of capacity and the limit.',
     'if (a * b < 40) { return a * b; } return 40;'),
    ('port', 'Double b and subtract a. If this result is zero return 8, otherwise return the result.',
     'let x = 2 * b - a; if (x == 0) { return 8; } return x;'),
]
VALID = [
    ('pearl', 'Return a plus 3 when a is at least b, and b plus 1 otherwise.',
     'if (a >= b) { return a + 3; } return b + 1;'),
    ('cedar', 'Return 9 for b less than a, 0 for a tie, and 2 otherwise.',
     'if (b < a) { return 9; } if (a == b) { return 0; } return 2;'),
    ('order', 'There are a prepaid tickets for b visitors. Return two dollars for each unused ticket, with zero as the minimum.',
     'if (a > b) { return 2 * (a - b); } return 0;'),
    ('mint', 'Let cost be twice a plus b. Return zero if cost is below 4, otherwise return cost minus 3.',
     'let cost = 2 * a + b; if (cost < 4) { return 0; } return cost - 3;'),
]
DEV = [
    ('cotton', 'If b is strictly below a return b squared. In every other case return the sum of the inputs.',
     'if (b < a) { return b * b; } return a + b;'),
    ('levels', 'Return 2 for a negative a, return b for a equal to zero and return b minus 1 for a positive a.',
     'if (a < 0) { return 2; } if (a == 0) { return b; } return b - 1;'),
    ('meter', 'The first b minutes are free. For a minutes of use, return the charge at three cents for each additional minute, with no refund.',
     'if (a > b) { return 3 * (a - b); } return 0;'),
    ('cloud', 'Use the intermediate quantity a plus three times b. Return its negative when it is negative, or add 2 to it otherwise.',
     'let x = a + 3 * b; if (x < 0) { return -x; } return x + 2;'),
    ('brush', 'For equal inputs return their product. Otherwise subtract a from b.',
     'if (a == b) { return a * b; } return b - a;'),
    ('signal', 'When a is larger, return 4. For equal values return -2. When b is larger return 5.',
     'if (a > b) { return 4; } if (a == b) { return -2; } return 5;'),
    ('park', 'Parking costs a times b cents. Cap the total at 25 cents. Return the capped total.',
     'if (a * b > 25) { return 25; } return a * b;'),
    ('field', 'Subtract twice a from b. If the difference exceeds 5, return the difference minus 5. Otherwise return twice the difference.',
     'let d = b - 2 * a; if (d > 5) { return d - 5; } return 2 * d;'),
    ('yacht', 'When a is no more than b return 3 times a. For all other inputs return b minus 2.',
     'if (a <= b) { return 3 * a; } return b - 2;'),
    ('boulder', 'When b is less than 1 return a plus 2. When b is above 8 return a minus 2. Otherwise return 1.',
     'if (b < 1) { return a + 2; } if (b > 8) { return a - 2; } return 1;'),
    ('wagon', 'A wagon carries up to b boxes. A worker has a boxes. Return the number loaded if they load as many as possible.',
     'if (a < b) { return a; } return b;'),
    ('star', 'Compute the square of a plus b, meaning multiply their sum by itself. Return 9 when this square exceeds 9 and the square otherwise.',
     'let s = a + b; let p = s * s; if (p > 9) { return 9; } return p;'),
    ('amber', 'If the two numbers are unequal return a minus b. Otherwise return four more than a.',
     'if (a != b) { return a - b; } return a + 4;'),
    ('cliff', 'Clamp the difference a minus b to the inclusive range from -2 to 3 and return it.',
     'let d = a - b; if (d < -2) { return -2; } if (d > 3) { return 3; } return d;'),
    ('studio', 'A studio charges a groups b dollars each. It also charges a flat fee of 4 dollars if there are fewer than 3 groups. Return the bill.',
     'if (a < 3) { return a * b + 4; } return a * b;'),
    ('scale', 'Let t be the product of a and b minus 1, computed by multiplying first. If t equals 3 return 0, otherwise return t plus 6.',
     'let t = a * b - 1; if (t == 3) { return 0; } return t + 6;'),
]


def records(data):
    for i, (name, question, code) in enumerate(data):
        prompt = (f'Write a Hemlock function named {name} with integer parameters a and b in that order. '
                  f'{question} Use simple arithmetic and conditional returns. '
                  'Output only this one function, no calls, comments, code fences or explanation.')
        answer = 'fn '+name+'(a, b) {\n    '+code.replace('} ', '}\n    ')+'\n}'
        tree = Grammar(answer).program(name)
        values = [result(tree, {'a': a, 'b': b}) for a, b in GRID]
        assert all(type(v) is int for v in values)
        yield dict(id=name, name=name, family=FAMILIES[i % 4], prompt=prompt), answer, values


def build(folder):
    folder.mkdir(mode=0o700, exist_ok=False)
    seen, names = set(), set()
    for label, data in [('train', FIT), ('validation', VALID), ('dev', DEV)]:
        prompts, answers, keys = [], {}, {}
        for row, answer, values in records(data):
            assert row['id'] not in names and tuple(values) not in seen, row['id']
            names.add(row['id'])
            seen.add(tuple(values))
            prompts.append(row)
            answers[row['id']] = answer
            keys[row['id']] = values
        for suffix, obj in [('prompts', prompts), ('keys', keys), ('answers', answers)]:
            raw = json.dumps(obj, sort_keys=True, indent=1).encode()+b'\n'
            filename = f'{label}-{suffix}.json'
            (folder / filename).write_bytes(raw)
            print(hashlib.sha256(raw).hexdigest(), filename)


if __name__ == '__main__':
    build(Path(sys.argv[1]))
