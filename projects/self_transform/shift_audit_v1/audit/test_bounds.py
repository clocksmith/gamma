from methods import setup, exact, prefix, woodbury
from fast import decide, certify
import numpy as np


def test():
    rng = np.random.default_rng(127)
    n = 0
    for d in [4, 16, 40, 80]:
        for b in [2, 10, 40]:
            for steps in [1, 5, 16, 17, 31]:
                for scale in [0.0, 0.01, 1.0, 10.0]:
                    X = rng.normal(size=((steps + 3) * b, d)) * scale
                    y = rng.normal(size=len(X))
                    data, m = setup(X, y, 3, b)
                    full = (*data[:-1], np.inf)
                    truth = exact(*full)[0]
                    for f in [prefix, woodbury]:
                        assert np.isclose(f(*full)[0], truth, atol=1e-6, rtol=1e-7)
                    for k, j in [(13, 1), (16, 4)]:
                        a, u = decide(*data, k=k, iters=j)
                        assert a - 1e-7 <= truth <= u + 1e-7, (a, truth, u)
                    for gate in [m * 0.98, truth * 1.0001, truth * 0.9999]:
                        args = (*data[:-1], gate)
                        for f in [prefix, woodbury, exact, certify]:
                            low, yes = f(*args)[:2]
                            assert yes == (truth <= gate) and low <= truth + 1e-6
                    n += 1
    print(
        n,
        "streams PASS, both bounds, two block schedules, exact decision and near threshold controls",
    )


if __name__ == "__main__":
    test()
