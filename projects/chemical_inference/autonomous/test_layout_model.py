"""Constructed checks for the layout objective and exact decoder."""

import itertools
import math
import random
import unittest

from autonomous import layout_model


def _fixture(seed=6101):
    rng = random.Random(seed)
    train = []
    for _ in range(24):
        full = ["0"] * 128
        for _ in range(6):
            row = rng.randrange(8)
            col = rng.randrange(16)
            for dy in range(rng.randrange(1, 5)):
                for dx in range(rng.randrange(1, 8)):
                    if row + dy < 8 and col + dx < 16:
                        full[(row + dy) * 16 + col + dx] = "1"
        train.append("".join(full))
    return train


def _mask(full, top, left, height, width):
    return "".join(
        "?" if top <= i // 16 < top + height and left <= i % 16 < left + width else bit
        for i, bit in enumerate(full)
    )


def _patches(full):
    for row in range(7):
        for col in range(15):
            i = row * 16 + col
            yield int(full[i : i + 2] + full[i + 16 : i + 18], 2)


def _reference_weights(train):
    counts = [1] * 16
    for full in train:
        for patch in _patches(full):
            counts[patch] += 1
    return tuple(round(math.log(n / sum(counts)) * (1 << 20)) for n in counts)


def _reference_score(weights, full):
    return sum(weights[patch] for patch in _patches(full))


def _enumerate_small(weight, observed):
    missing = [i for i, bit in enumerate(observed) if bit == "?"]
    full = list(observed)
    best = -math.inf
    for bits in itertools.product("01", repeat=len(missing)):
        for i, bit in zip(missing, bits):
            full[i] = bit
        best = max(best, _reference_score(weight, "".join(full)))
    return best


def _dense_stripe_max(weights, observed):
    # Independent reference: visit all 16 columns and score all seven patches
    # between each pair of complete columns, including constant factors.
    stripes = []
    for col in range(16):
        observed_col = observed[col::16]
        choices = ["01" if bit == "?" else bit for bit in observed_col]
        stripes.append(tuple("".join(bits) for bits in itertools.product(*choices)))

    def pair(left, right):
        return sum(
            weights[int(left[row] + right[row] + left[row + 1] + right[row + 1], 2)]
            for row in range(7)
        )

    values = dict.fromkeys(stripes[0], 0)
    for stripe in stripes[1:]:
        values = {
            right: max(value + pair(left, right) for left, value in values.items())
            for right in stripe
        }
    return max(values.values())


class LayoutModelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train = _fixture()
        cls.model = layout_model.fit(cls.train)
        cls.weights = _reference_weights(cls.train)

    def _assert_completion(self, observed, full):
        self.assertEqual(len(full), len(observed))
        self.assertLessEqual(set(full), {"0", "1"})
        self.assertTrue(all(old == "?" or old == new for old, new in zip(observed, full)))

    def test_score_matches_direct_patch_counting(self):
        self.assertEqual(self.model.patch_weights, self.weights)
        self.assertEqual(self.model.fit_work["training_patch_observations"], 24 * 105)
        for full in self.train + ["01" * 64, "0" * 128, "1" * 128]:
            self.assertEqual(
                layout_model.score(self.model, full) * (1 << 20),
                _reference_score(self.weights, full),
            )

    def test_small_exact_against_exhaustive_search(self):
        for i, (top, left) in enumerate(((0, 0), (0, 12), (5, 0), (5, 12), (2, 6))):
            with self.subTest(top=top, left=left):
                observed = _mask(self.train[i + 18], top, left, 3, 4)
                full = layout_model.solve(self.model, observed)
                self._assert_completion(observed, full)
                self.assertEqual(_reference_score(self.weights, full), _enumerate_small(self.weights, observed))

    def test_large_exact_against_dense_stripe_search(self):
        for i, (top, left) in enumerate(((0, 0), (1, 4), (3, 8))):
            with self.subTest(top=top, left=left):
                observed = _mask(self.train[i + 14], top, left, 5, 8)
                full = layout_model.solve(self.model, observed)
                self._assert_completion(observed, full)
                self.assertEqual(
                    _reference_score(self.weights, full), _dense_stripe_max(self.weights, observed)
                )

    def test_work_counts_include_rim_and_interior(self):
        for height, width, expected in ((3, 4, (20, 406, 238, 119)), (5, 8, (54, 4958, 3822, 1911))):
            with self.subTest(height=height, width=width):
                observed = _mask(self.train[-1], 1, 1, height, width)
                full, work = layout_model.solve_with_work(self.model, observed)
                self.assertEqual(full, layout_model.solve(self.model, observed))
                self.assertEqual(
                    tuple(work[key] for key in (
                        "active_patch_factors", "factor_additions", "transition_candidates", "state_comparisons"
                    )),
                    expected,
                )
                self.assertEqual(work["peak_candidate_states"], 1 << (height + 2))
                _, corner_work = layout_model.solve_with_work(
                    self.model, _mask(self.train[-1], 0, 0, height, width)
                )
                self.assertEqual(corner_work["active_patch_factors"], height * width)

    def test_equal_scores_have_deterministic_completion(self):
        # Across sixteen uniform local parities each oriented patch occurs
        # equally often, so all complete layouts have exactly the same score.
        train = [
            "".join(pattern[(row % 2) * 2 + col % 2] for row in range(8) for col in range(16))
            for pattern in itertools.product("01", repeat=4)
        ]
        model = layout_model.fit(train)
        self.assertEqual(len(set(model.patch_weights)), 1)
        observed = _mask(self.train[-1], 1, 1, 5, 8)
        self.assertEqual(layout_model.solve(model, observed), observed.replace("?", "0"))

    def test_validation(self):
        full = self.train[0]
        answer, work = layout_model.solve_with_work(self.model, full)
        self.assertEqual(full, answer)
        self.assertFalse(any(work.values()))
        for invalid in (full[:-1], "2" + full[1:], "?" + full[1:]):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    layout_model.score(self.model, invalid)
                with self.assertRaises(ValueError):
                    layout_model.solve(self.model, invalid)
        for invalid_hole in (_mask(full, 0, 0, 3, 5), _mask(full, 0, 0, 3, 4).replace("?", "0", 1)):
            with self.assertRaises(ValueError):
                layout_model.solve(self.model, invalid_hole)
        with self.assertRaises(ValueError):
            layout_model.fit([])


if __name__ == "__main__":
    unittest.main()
