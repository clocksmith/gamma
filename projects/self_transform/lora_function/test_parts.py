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
        for part in ('gate', 'look', 'carry', 'core', 'core+look'):
            self.assertEqual(chosen(part) | chosen('no-' + part), WHOLE)
            self.assertFalse(chosen(part) & chosen('no-' + part))
        self.assertEqual(chosen('core+look'), chosen('core') & chosen('look'))
        self.assertEqual(len(chosen('core')), 72)

    def test_refuses_an_unknown_part(self):
        with self.assertRaises(ValueError):
            parts.keep('middle')


if __name__ == '__main__':
    unittest.main()
