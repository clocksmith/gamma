import unittest

from grade import grade


def call(i, choice, steps):
    return dict(id=str(i), choice=choice, steps=steps, wall_ns=1, think=dict(tokens=steps, started=True, closed=True))


class Grade(unittest.TestCase):
    def setUp(self):
        self.requests = [dict(id=str(i), options=['x', 'y']) for i in range(20)]
        self.key = {str(i): 'x' for i in range(20)}
        self.stock = [call(i, int(i == 0), 100) for i in range(20)]

    def arm(self, wrong, steps):
        return grade(self.requests, self.key, self.stock, dict(a=[call(i, int(i in wrong), steps) for i in range(20)]))['a']

    def test_counts_new_and_lost_answers(self):
        got = self.arm({1, 2}, 75)
        self.assertEqual((got['right'], got['new'], got['lost'], got['share']), (18, 1, 2, .75))

    def test_needs_both_the_answers_and_the_saving(self):
        self.assertTrue(self.arm(set(range(6)), 75)['qualifies'])
        self.assertFalse(self.arm(set(range(7)), 75)['qualifies'])
        self.assertFalse(self.arm({0}, 76)['qualifies'])

    def test_refuses_other_requests(self):
        with self.assertRaises(ValueError):
            grade(self.requests, self.key, self.stock, dict(a=self.stock[1:]))


if __name__ == '__main__':
    unittest.main()
