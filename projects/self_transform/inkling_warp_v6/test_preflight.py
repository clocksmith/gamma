import itertools
import unittest
from preflight import screen


class Headroom(unittest.TestCase):
    def test_sign_floor(self):
        for gain in itertools.product(range(-2, 3), repeat=4):
            # Reserve exactly the potential positive gains as base errors.
            n = sum(x > 0 for x in gain)
            p = (
                sum(
                    sum(x * y for x, y in zip(gain, sign)) >= sum(gain)
                    for sign in itertools.product((-1, 1), repeat=4)
                )
                / 16
            )
            self.assertGreaterEqual(p, 2.0 ** (-n))

    def test_threshold(self):
        rows = [dict(block=i, id=i, gold="YES", answer="NO") for i in range(6)]
        self.assertTrue(screen(rows[:5])["reject_on_development"])
        self.assertFalse(screen(rows)["reject_on_development"])
        self.assertTrue(
            screen([dict(r, block=1) for r in rows])["reject_on_development"]
        )
        with self.assertRaises(ValueError):
            screen(rows + rows)
