import unittest
import numpy as np
import lattice_subspace_mve as m


class Test(unittest.TestCase):
    def test_q16(self):
        q, s = m.rowgrid([np.array([[0.0, 0.0], [1.0, -2.0]])])
        self.assertTrue(np.array_equal(m.matrix(q, s)[0], [[0, 0], [1, -2]]))

    def test_packet(self):
        q, s = m.q16(np.arange(6 * 32).reshape(6, 32) / 250)
        a = m.packet(28, 0, [23] * 16)
        b = m.packet(30, 0, [12] * 16)
        m.audit(q, s, a, b)
        self.assertLessEqual(len(a), 200)

    def test_capture(self):
        u = np.eye(8)
        b = [(u, u, np.zeros(8))]
        k, _ = m.project([u], b, [np.ones((8, 1))], False)
        self.assertAlmostEqual(k, 1.0)
        k, n = m.project([np.roll(u, 1, axis=0)], b, [np.ones((8, 1))], True)
        self.assertAlmostEqual(k, 0.0)
        self.assertTrue(np.array_equal(b[0][0], u))
        self.assertFalse(np.array_equal(n[0][1], u))

    def test_equal_fork(self):
        rng = np.random.default_rng(9)
        q, s = m.rowgrid([rng.normal(size=(16, 561)), rng.normal(size=(6, 16))])
        initial = m.fingerprint(q, s)
        b = m.factors(q, 123)
        batch = (rng.normal(size=(18, 561)), rng.integers(0, 6, 18))
        for live in [True, False]:
            w, c, bank, p = m.adapt_basis(q, s, b, batch, live)
            self.assertEqual(m.fingerprint(q, s), initial)
            self.assertEqual(len(bytes.fromhex(p)), 16)
        w, p = m.coords(q, s, batch)
        self.assertEqual(m.fingerprint(q, s), initial)
        self.assertEqual(len(bytes.fromhex(p)), 192)

    def test_holm(self):
        self.assertEqual(m.holm(dict(a=0.01, b=0.015)), dict(a=0.02, b=0.02))


if __name__ == "__main__":
    unittest.main()
