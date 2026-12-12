import numpy as np
from study import Rule, apply, dev, run
from tempfile import TemporaryDirectory
import json
from pathlib import Path


def test():
    rng = np.random.default_rng(431)
    with TemporaryDirectory() as tmp:
        path = Path(tmp)
        events = dev()[:32]
        cfg = {
            "live": (400, "live"),
            "fixed": (400, "fixed"),
            "adam": (0, "adam0.003"),
            "static": (400, "static"),
        }
        run(events, 30, cfg, str(path / "a"))
        events[30]["y"][15:] = [1] * len(events[30]["y"][15:])
        run(events, 30, cfg, str(path / "b"))
        a, b = [json.loads((path / (p + ".json")).read_text()) for p in ("a", "b")]
        assert all(a[k][0] == b[k][0] for k in a)
        assert a["fixed"][0] == a["live"][0] == a["static"][0]
        events[30]["y"][5:15] = [1] * 10
        run(events, 30, cfg, str(path / "c"))
        c = json.loads((path / "c.json").read_text())
        assert all(c[k][0]["p5"] == b[k][0]["p5"] for k in a)
    r = Rule(400, "live")
    g = np.eye(7) * 400
    v = np.zeros(7)
    for j in range(30):
        x = rng.normal(size=(23, 7))
        y = rng.normal(size=23)
        r.step(x, y, j >= 10)
        g += x.T @ x * (100 / 23)
        v += x.T @ y * (100 / 23)
        assert np.max(abs(r.w - np.linalg.solve(g, v))) < 1e-12
    a = np.arange(-32768, 32768, dtype=np.int32)
    y = apply(a / 4096.0, -a / 4096.0)
    assert np.all(y == 1)
    try:
        apply(np.array([5.0]), np.array([4.0]))
    except AssertionError:
        pass
    else:
        raise ValueError("overflow accepted")
    print(
        "PASS reveal order, fork parity, exact weighted ridge, int16 rollback, overflow rejection"
    )


if __name__ == "__main__":
    test()
