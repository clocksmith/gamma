"""The arms of cost.py write the request they promise, and an arm without a part installs nothing. The worker's own modules are stood in for."""
from pathlib import Path
import sys
import types
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent/'char'))
import adapter  # noqa: E402

NAMES = dict(ask=(), cpu=(), generate=(), passes=(), think=(), common=('check', 'clock', 'log', 'sha', 'write'), inkling=('TOKENIZER',))
real = {n: sys.modules.get(n) for n in NAMES}
sys.modules.update({n: types.SimpleNamespace(**dict.fromkeys(x)) for n, x in NAMES.items()})
sys.modules['common'].clock = lambda: 0
import cost  # noqa: E402

for n, module in real.items():
    sys.modules.pop(n) if module is None else sys.modules.update({n: module})

ROW = dict(id='alias-0-1', ask='Records:\nREC-1001 ...\nQuestion: which state?')
SHOTS = [dict(id='a', ask='Ledger A', reply='ANSWER: B\nEVIDENCE: REC-2002'), dict(id='u', ask='Ledger U', reply='ANSWER: U\nEVIDENCE: NONE')]


class Arms(unittest.TestCase):
    def test_plain_arms_keep_the_request(self):
        for arm, level in (('stock-think', '0.2'), ('core-think', '0.2'), ('stock-0.1', '0.1')):
            row, got = cost.request(ROW, arm, SHOTS)
            self.assertEqual((row, got), (ROW, level))

    def test_brief_adds_one_sentence_at_the_end(self):
        row, level = cost.request(ROW, 'stock-brief', SHOTS)
        self.assertEqual((row['ask'], level), (ROW['ask'] + '\nThink in under 30 words.', '0.2'))

    def test_fewshot_puts_both_solved_ledgers_first(self):
        row, level = cost.request(ROW, 'fewshot', SHOTS)
        self.assertEqual(level, '0')
        self.assertTrue(row['ask'].endswith('Now answer this ledger:\n\n' + ROW['ask']))
        first, second = row['ask'].index('Ledger A'), row['ask'].index('Ledger U')
        self.assertLess(first, row['ask'].index('ANSWER: B\nEVIDENCE: REC-2002'))
        self.assertLess(row['ask'].index('ANSWER: B'), second)
        self.assertLess(second, row['ask'].index('ANSWER: U\nEVIDENCE: NONE'))
        self.assertEqual(row['id'], ROW['id'])

    def test_only_level_zero_shuts_the_thought(self):
        special = [1, 2, 3, 4, 5]
        self.assertEqual(cost.marks(special, '0'), [-1, 2, 3, 4, 5])
        self.assertEqual(cost.marks(special, '0.1'), special)
        self.assertEqual(cost.marks(special, '0.2'), special)

    def test_only_core_think_carries_a_part(self):
        self.assertEqual({a for a, v in cost.ARMS.items() if v[3]}, {'core-think'})
        self.assertEqual(cost.ARMS['core-think'][:3], cost.ARMS['stock-think'][:3])

    def test_the_order_turns_every_batch(self):
        two, three = ['stock-think', 'core-think'], ['stock-0.1', 'stock-brief', 'fewshot']
        self.assertEqual([cost.rotation(two, n) for n in range(4)], [two, two[::-1], two, two[::-1]])
        self.assertEqual([cost.rotation(three, n)[0] for n in range(4)], ['stock-0.1', 'stock-brief', 'fewshot', 'stock-0.1'])
        self.assertTrue(all(sorted(cost.rotation(three, n)) == sorted(three) for n in range(4)))

    def test_a_turn_without_a_part_installs_nothing(self):
        layers = [dict(w=object())]
        before = dict(layers[0])
        with cost.Turn(layers, {}, None) as turn:
            self.assertEqual(layers[0], before)
        self.assertEqual(turn.ns, 0)


if __name__ == '__main__':
    unittest.main()
