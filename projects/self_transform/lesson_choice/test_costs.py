"""Cost attribution uses the original public receipts. It needs no new scores or inference."""
import unittest

from context import get
from costs import HERE, ORIGINAL, prior


class Attribution(unittest.TestCase):
    def test_feedback_partition(self):
        teaching = HERE/'evidence/teaching'
        data = get(teaching/'support.json')
        later = get(teaching/'requests.json')
        bill = prior('teaching', data, later)
        self.assertEqual(bill['feedback']['wall_ns'] + bill['later']['wall_ns'],
                         get(ORIGINAL/'teach-costs.json')['base_ns'])
        self.assertEqual(bill['later_peer']['calls'], 120)
        later[0] = later[1]
        with self.assertRaises(ValueError):
            prior('teaching', data, later)
