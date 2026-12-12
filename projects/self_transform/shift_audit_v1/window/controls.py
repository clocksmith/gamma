import numpy as np
from windowed import setup, bracket, exact, woodbury, dual
from ref.judge import oracle


def test():
    rng = np.random.default_rng(414)
    for d in (8, 32, 50):
        for n in (1, 7, 12, 16, 32):
            for scale in (0.0, 0.1, 1.0, 2.0):
                shape = ((24 + n) * 8, d)
                x = rng.normal(size=shape) * scale
                y = rng.normal(size=len(x))
                z = x, y, 24, 8
                a, b = oracle(*z)
                data, m = setup(*z)
                assert np.allclose((a, b), setup(*z, fused=True))
                assert np.isclose(b, m)
                lo, hi = bracket(*data, k=12, steps=7)
                assert lo - 1e-7 <= a <= hi + 1e-7
                for f in (exact, woodbury, dual):
                    for gate in [0.98 * b, 1.0001 * a, 0.9999 * a]:
                        v, q = f(*data[:-1], gate)[:2]
                        assert v <= a + 1e-7 and q == (a <= gate)
    print("60 sliding streams pass")


if __name__ == "__main__":
    test()
