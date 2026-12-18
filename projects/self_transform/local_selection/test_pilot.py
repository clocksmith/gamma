import unittest
import json

from grade import compare, grade, possible
from predict import HERE, packed, records

from predict import CUTOFF, fit, select, predict


class SelectionTest(unittest.TestCase):
    def test_strict_boundary_and_agreement(self):
        self.assertEqual(select('10', '11', True, [-1, CUTOFF]), ('10', '10'))
        self.assertEqual(select('10', '01', True, [.9, .1]), ('01', '11'))
        self.assertEqual(select('10', '01', False, [-1, -1]), ('10', '10'))

    def test_ridge(self):
        self.assertEqual(fit([]), (0., 0.))
        self.assertEqual(fit([(0., '0'), (0., '0')]), (-.5, 0.))

    def test_no_lookahead(self):
        teach = [('j01', 'early', [1., -1.], '00', [0., 0.], None)] * 16
        later = [('j01', 'first', [1., -1.], None, [-1., 1.], '01')]
        self.assertEqual(predict(teach + later), predict(teach + later * 2)[:1])
        with self.assertRaises(ValueError):
            predict(teach[:-1] + later)
        with self.assertRaises(ValueError):
            predict(teach + later + teach[:1])


    def test_bounds_are_conditional(self):
        r = dict(choices=dict(inkling='01', rules='10'), truth='00', peer='00', warned=True)
        self.assertFalse(possible(r, False, False))
        self.assertTrue(possible(r, True, False))
        self.assertTrue(possible(r, False, True))
        r['warned'] = False
        self.assertFalse(possible(r, True, True))

    def test_job_omission(self):
        rows = [dict(id='j01-01', truth='00', choices={'a': '00', 'b': '10'}),
                dict(id='j02-01', truth='01', choices={'a': '11', 'b': '01'})]
        result = compare(rows, 'a', 'b')
        self.assertEqual(result['omit_one'], [-1, 1])
        self.assertEqual((result['repairs'], result['spoiled']), (1, 1))

    def test_pinned_replay(self):
        raw = b''.join(map(packed, predict(records())))
        self.assertEqual(raw, (HERE / 'predictions.jsonl').read_bytes())
        summary, _ = grade(raw)
        self.assertEqual(summary, json.loads((HERE / 'summary.json').read_bytes()))
        self.assertFalse(summary['advance'])


if __name__ == '__main__':
    unittest.main()
