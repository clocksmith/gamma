"""Cross-host replay must detect drift, a changed observation or a changed decision."""

from copy import deepcopy
from pathlib import Path
import unittest

from panel import read
from compare import compute, compare
import route_pair
from portable import compare_hosts, other_host, same_forecasts


class Portable(unittest.TestCase):
    def setUp(self):
        self.w = read(Path(__file__).resolve().parent / "used.json")["ask"]["D"]
        rows = [dict(id=str(i), gap=(i - 8) / 3) for i in range(20)]

        def local(row):
            return (
                dict(
                    **row,
                    C=[0.0, 1.0, 2.0],
                    prompt_sha="x",
                    tokens=4,
                    tap_bytes=20,
                    render_ns=1,
                    C_ns=1,
                ),
                row["gap"] * 0.2,
                row["gap"] * 0.7,
            )

        self.full, self.skip = [
            compute(rows, name, self.w, local, float) for name in ("full", "skip")
        ]

    def test_forecast_counts(self):
        raw = dict(FD=dict(predicted_net=1.0, actual_net=-2))
        alt = deepcopy(raw)
        alt["FD"]["predicted_net"] += 1e-15
        same_forecasts(alt, raw)
        alt["FD"]["actual_net"] += 1
        with self.assertRaisesRegex(ValueError, "forecast counts"):
            same_forecasts(alt, raw)
        alt["FD"]["actual_net"] = -2
        alt["FD"]["predicted_net"] += 1e-8
        with self.assertRaisesRegex(ValueError, "forecast arithmetic"):
            same_forecasts(alt, raw)

    def test_separate_hosts(self):
        a, b = self.full, self.skip
        k = b["ranking"]["ids"][0]
        a["ranking"]["scores"][k] += 1e-15
        with self.assertRaisesRegex(ValueError, "recorded priorities"):
            compare_hosts(a, b, self.w)
        b["ranking"]["scores"][k] = a["ranking"]["scores"][k]
        with self.assertRaises(ValueError):
            compare(a, b, self.w)
        before = deepcopy((a, b))
        self.assertEqual(compare_hosts(b, a, self.w), before)
        self.assertEqual((a, b), before)
        for r in (a, b):
            r["ranking"]["scores"][k] -= 1e-8
        with self.assertRaisesRegex(ValueError, "scalar drift"):
            compare_hosts(a, b, self.w)

    def test_observation_and_decision(self):
        altered = deepcopy(self.skip)
        altered["rows"][0]["gap"] += 1e-15
        with self.assertRaises(ValueError):
            compare_hosts(self.full, altered, self.w)
        self.skip["ranking"]["ids"].reverse()
        with self.assertRaisesRegex(ValueError, "winners"), other_host():
            route_pair.compare(self.full, self.skip, self.w)
        self.assertIs(route_pair.compare, compare)


if __name__ == "__main__":
    unittest.main()
