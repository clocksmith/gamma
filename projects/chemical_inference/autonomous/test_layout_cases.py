import unittest

import layout_cases as data


class LayoutInputs(unittest.TestCase):
    def test_freeze(self):
        self.assertEqual(data.digest(), "6bab78e048f482c6913b771f73ef84a22304cd6ee00c942246825e3dd861aaaf")

    def test_no_cross_split_duplicates(self):
        train = data.training()
        cases = data.evaluation()
        self.assertEqual(len(train), 456)
        self.assertTrue(all(len(t) == 128 and set(t) <= {"0", "1"} for t in train))
        self.assertEqual(len(cases), 222)
        self.assertEqual(len({o for _, o, _ in cases}), len(cases))
        self.assertTrue(set(train).isdisjoint(t for _, _, t in cases))

    def test_paired_masks(self):
        cases = data.evaluation()
        for a, b in zip(cases[::2], cases[1::2]):
            self.assertEqual((a[0], a[2]), (b[0], b[2]))
            for (_, obs, truth), (top, left, h, w) in zip((a, b), data.MASKS):
                self.assertEqual(len(obs), 128)
                self.assertEqual(len(truth), 128)
                self.assertLessEqual(set(truth), {"0", "1"})
                mask = {16*y+x for y in range(top, top+h) for x in range(left, left+w)}
                self.assertEqual(obs, "".join("?" if i in mask else v for i, v in enumerate(truth)))
