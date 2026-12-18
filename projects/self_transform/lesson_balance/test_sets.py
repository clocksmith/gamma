import unittest
import numpy as np

from credit import attribution
from sets import BITS, enumerate_field, subset_gaps


class Check(unittest.TestCase):
    def test_interaction(self):
        x = BITS.astype(np.int64)
        got = attribution(2*x[:, 0] - x[:, 0]*x[:, 1])
        self.assertEqual(got, [1.5, -.5] + [0]*14)

    def test_singleton_and_scales(self):
        rng = np.random.default_rng(111)
        x = rng.normal(size=(24, 18))
        x /= np.linalg.norm(x, axis=1, keepdims=True)
        p = np.tanh(rng.standard_normal(16))
        y = 2*rng.integers(0, 2, 16)-1
        q = np.tanh(rng.standard_normal(8))
        votes, _ = enumerate_field(x, p, y, q)
        for k in range(1, 17):
            chosen = np.sort(rng.choice(16, k, replace=False))
            mask = sum(1<<i for i in chosen)
            actual = subset_gaps(x@x.T, p, y, q, chosen[None, :])[0]
            center = x[chosen].mean(0)
            scale = max(.015, np.square(x[chosen]-center).sum()/k)**.5
            t = np.column_stack((np.ones(k), p[chosen], (x[chosen]-center)/scale))
            u = np.column_stack((np.ones(8), q, (x[16:]-center)/scale))
            # Solve in feature space so this check does not reuse the batched solver.
            expected = q+u@np.linalg.solve(t.T@t+2*np.eye(t.shape[1]), t.T@(y[chosen]-p[chosen]))
            np.testing.assert_allclose(expected, actual, rtol=0, atol=1e-12)
            self.assertEqual(votes[mask], sum(int(v>0)<<j for j, v in enumerate(expected)))
