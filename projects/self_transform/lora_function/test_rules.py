"""The 10% rule at its boundary, and the refusal to install from an unfinished fitting run. Needs the ST14 runtime to import."""
from decimal import Decimal
import random

from fit import compare
from install import finished

rng = random.Random(3)
for _ in range(1000):
    b = Decimal(rng.randrange(1, 10**9)) / 10**9
    assert compare(str(b), str(b*9/10)) == (True, .1)
    assert not compare(str(b), str(b*9/10 + Decimal('1e-12')))[0]
assert compare(0., 0.) == (False, None) and compare(0., .2) == (False, None)
assert compare(.4, .5)[0] is False and compare(.4, .5)[1] < 0

good = [dict(event='saved', name=n, bits=1, sha=n) for n in ('constant', 'sine')] + [dict(event='winner', name='sine', bits=1)]
good += [dict(event='scored', name=n, bits=1) for n in ('constant', 'sine')] + [dict(event='complete', fits=2)]
assert finished(good, '0\n') == {'constant-1': 'constant', 'sine-1': 'sine'}
bad = {'exit': (good, '1'), 'crashed': (good[:-1], '0'), 'no winner': (good[:2] + good[3:], '0'),
       'unscored': (good[:3] + good[4:], '0'), 'missing file': (good[1:], '0'), 'empty': ([], '0')}
for name, case in bad.items():
    try:
        finished(*case)
    except ValueError:
        continue
    raise AssertionError('accepted: ' + name)
print('rules ok')
