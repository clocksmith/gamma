import unittest

from grade import grade


class Grade(unittest.TestCase):
    def setUp(self):
        self.ids = [f'a{n:02d}-x-{k}' for n in range(20) for k in range(3)]
        self.key = dict.fromkeys(self.ids, 'yes')
        self.options = dict.fromkeys(self.ids, ['yes', 'no'])

    def arm(self, steps, wrong=0):
        return [dict(id=i, choice=int(n < wrong), steps=steps + n % 3) for n, i in enumerate(self.ids)]

    def run_(self, **arms):
        return grade(self.key, self.options, arms)

    def test_swift_must_beat_the_cheapest_close_rival(self):
        self.assertTrue(self.run_(stock=self.arm(100), r4=self.arm(80), cap=self.arm(90))['goes_on'])
        got = self.run_(stock=self.arm(100), r4=self.arm(80), cap=self.arm(90), push=self.arm(70))
        self.assertEqual((got['goes_on'], got['best_simple']), (False, 'push'))

    def test_a_rival_that_breaks_answers_does_not_count(self):
        got = self.run_(stock=self.arm(100), r4=self.arm(80), push=self.arm(70, wrong=6))
        self.assertEqual((got['goes_on'], got['best_simple']), (True, 'stock'))

    def test_swift_must_stay_close_to_stock(self):
        self.assertFalse(self.run_(stock=self.arm(100), r4=self.arm(80, wrong=6))['goes_on'])
        self.assertTrue(self.run_(stock=self.arm(100), r4=self.arm(80, wrong=5))['goes_on'])

    def test_frontier_shows_a_trade_the_shared_margin_hides(self):
        got = self.run_(stock=self.arm(100), r4=self.arm(80, wrong=3), push=self.arm(70, wrong=4), cap=self.arm(90))
        self.assertEqual((got['best_simple'], got['goes_on'], got['frontier'], got['cheapest_at_least_as_right']),
                         ('push', False, ['r4', 'push', 'cap'], 'cap'))


if __name__ == '__main__':
    unittest.main()
