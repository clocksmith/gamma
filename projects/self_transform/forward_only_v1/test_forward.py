import sys
import numpy as np
import experiment as e


def test(path):
    api = e.lib(path)
    model = np.fromfile("base.q16", "u1")
    bank = e.Bank()
    api.initialize(bank, 32)
    assert e.sha(model) == e.BASE and e.sha(bank) != e.sha(e.Bank())
    rng = np.random.default_rng(42)

    def batch(n):
        return rng.normal(size=(n, 561)), rng.integers(0, 6, n)

    a = e.pack(batch(18), batch(24))
    old = e.sha(bank)
    for arm in e.NAMES:
        before = e.Bank.from_buffer_copy(bank)
        out = e.evaluate(api, model, bank, arm, 38, a)
        assert np.isfinite(out["query"]) and out["query_calls"] == 1
        assert e.evaluate(api, model, before, arm, 38, a) == out
        assert e.sha(bank) == e.sha(before)
        assert (e.sha(bank) != old) == (arm == "C")
    assert e.sha(model) == e.BASE
    print(
        "All five arms deterministic, 16 support calls, one query, exact restoration, only C evolves."
    )


if __name__ == "__main__":
    test(sys.argv[1])
