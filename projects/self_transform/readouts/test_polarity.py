"""Test the conditional random reference against full enumeration and answer reversal."""
from itertools import combinations, product
import unittest

from common import order
from policy import ARMS
from polarity import breakdown, matched


class Matched(unittest.TestCase):
    def test_enumeration(self):
        groups = [([-1, -1, 1, 0, 1, 1, 0], 3), ([-1, 0, 0, 0, 1, 1], 2), ([1], 1), ([], 0)]
        values = sorted(sum(map(sum, draw)) for draw in product(*(combinations(x, k) for x, k in groups)))
        indexes = [(len(values)*q-1)//40 for q in (1, 39)]
        self.assertEqual(matched(groups), dict(mean=sum(values)/len(values),
                                                interval=[values[i] for i in indexes]))
        with self.assertRaises(ValueError):
            matched([([1], 2)])

    def test_symmetry(self):
        rows = [dict(id=name, local=i % 2, peer=int(i % 7 == 0),
                     selected={m: int(i % 20 < 5) for m in ARMS})
                for i, name in enumerate(order()['test'])]
        labels = {r['id']: ('Yes' if i % 3 == 2 else 'No') for i, r in enumerate(rows)}
        first = breakdown(rows, labels)
        for row in rows:
            row['local'] ^= 1
            row['peer'] ^= 1
        second = breakdown(rows, {k: 'No' if s == 'Yes' else 'Yes' for k, s in labels.items()})
        self.assertEqual(first['all_items']['No'], second['all_items']['Yes'])
        for arm in ARMS:
            a, b = first['by_arm'][arm], second['by_arm'][arm]
            self.assertEqual(a['No'], b['Yes'])
            self.assertEqual(a['matched_net'], b['matched_net'])
            self.assertEqual(a['matched_errors'], b['matched_errors'])
        rows[0]['selected']['A'] = 0
        with self.assertRaises(ValueError):
            breakdown(rows, labels)
