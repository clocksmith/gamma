import unittest

from overlap import near, split

ROUND = dict(name='a', spec='Round x up to the next multiple of 16.', good='fn a(x: u32) -> u32 {\n  return (x + 15u) & ~15u;\n}')
SUM = dict(name='c', spec='Return the sum of the decimal digits.',
           good='fn c(v: u32) -> u32 {\n  var s = 0u;\n  for (var i = 0u; i < 4u; i++) { s += i; }\n  return s;\n}')


class Overlap(unittest.TestCase):
    def test_finds_a_renamed_helper(self):
        self.assertTrue(near(ROUND, dict(ROUND, name='b', spec='Align.', good=ROUND['good'].replace('x', 'size'))))
        self.assertTrue(near(ROUND, dict(SUM, name='b', spec='Round size up to the next multiple of 16.')))
        self.assertTrue(near(ROUND, dict(SUM, name='a')))
        self.assertFalse(near(ROUND, SUM))

    def test_drops_only_the_lookalike(self):
        drop, counts = split([ROUND], [dict(ROUND, name='b'), SUM])
        self.assertEqual(drop, {'b'})
        self.assertEqual((counts['near_before'], counts['near_after'], counts['dropped']), (1, 0, 1))


if __name__ == '__main__':
    unittest.main()
