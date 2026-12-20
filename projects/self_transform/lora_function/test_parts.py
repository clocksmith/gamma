"""Every part and its complement must split the adapter exactly. The worker's own modules are stood in for."""
from itertools import product
from pathlib import Path
import sys
import types
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent/'char'))
import adapter  # noqa: E402

NAMES = dict(ask=(), cpu=(), generate=(), passes=(), think=(), common=('check', 'clock', 'log', 'sha', 'write'), inkling=('TOKENIZER',))
real = {n: sys.modules.get(n) for n in NAMES}
sys.modules.update({n: types.SimpleNamespace(**dict.fromkeys(x)) for n, x in NAMES.items()})
import parts  # noqa: E402

for n, module in real.items():
    sys.modules.pop(n) if module is None else sys.modules.update({n: module})
WHOLE = set(product(range(24), adapter.SITES))


def chosen(part):
    return {k for k in WHOLE if parts.keep(part)(*k)}


class Parts(unittest.TestCase):
    def test_kinds_and_ranges_cover_everything_once(self):
        for group in (parts.KINDS, parts.RANGES):
            pieces = [chosen(p) for p in group]
            self.assertEqual(set().union(*pieces), WHOLE)
            self.assertEqual(sum(map(len, pieces)), len(WHOLE))

    def test_a_part_and_its_complement(self):
        self.assertEqual(chosen('all'), WHOLE)
        for part in ('gate', 'qk', 'relpos', 'vo', 'core', 'core+qk'):
            self.assertEqual(chosen(part) | chosen('no-' + part), WHOLE)
            self.assertFalse(chosen(part) & chosen('no-' + part))
        self.assertEqual(chosen('core+qk'), chosen('core') & chosen('qk'))
        self.assertEqual(len(chosen('core')), 72)

    def test_sizes_and_equal_parts(self):
        self.assertEqual({p: len(k) for p, k in parts.select(['all', 'no-qk', 'no-relpos', 'no-gate'], WHOLE).items()},
                         {'all': 144, 'no-qk': 96, 'no-relpos': 120, 'no-gate': 120})
        five = {k for k in WHOLE if k[1] != 'o_proj.gate_proj'}
        for bad in (['no-gate'], ['gate'], ['core', 'core'], ['vo', 'no-vo', 'no-no-vo']):
            with self.assertRaises(ValueError):
                parts.select(bad, five)

    def test_refuses_an_unknown_part(self):
        with self.assertRaises(ValueError):
            parts.keep('middle')


if __name__ == '__main__':
    unittest.main()
