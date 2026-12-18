"""Verify that calibration uses offered answers, including rejected and skipped replies."""

from pathlib import Path
import unittest

from panel import order, read
from value import account


class Counterfactuals(unittest.TestCase):
    def test_all_offers(self):
        model = read(Path(__file__).resolve().parent / "used.json")
        labels = {}
        rows = []
        for batch in order():
            for i, rid in enumerate(batch):
                labels[rid[:-1]] = "Yes" if i % 2 else "No"
                rows.append(
                    dict(
                        id=rid,
                        local=1,
                        gap=0.1,
                        C=[0.2, 0.4, 0.1],
                        D=[0.3, 0.6, 0.1],
                        peer=0,
                        selected={m: int(i < 5) for m in ("F0", "FC", "FD")},
                        accept={},
                    )
                )
        scores = {
            k: dict(correct=240) for k in ("local", "peer", "A", "N", "F0", "FC", "FD")
        }
        result = account(rows, labels, model, scores)
        self.assertEqual(result["ceiling"], 360)
        self.assertEqual(result["available"]["all"]["repairs"], 240)
        self.assertEqual(result["available"]["negative_yes"]["losses"], 120)
        for values in result["forecasts"].values():
            self.assertEqual(values["all"]["zero_mean_squared_error"], 1)
            self.assertEqual(values["chosen"]["actual_net"], 0)
            self.assertEqual(values["skipped"]["n"], 360)
        with self.assertRaisesRegex(ValueError, "order"):
            account(rows[::-1], labels, model, scores)


if __name__ == "__main__":
    unittest.main()
