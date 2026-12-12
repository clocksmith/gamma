import sys
import json
from pathlib import Path
from ref.judge import score


def verify(d):
    rows = json.loads((d / "results.json").read_text())
    extra = json.loads((d / "additional.json").read_text())
    assert len(rows) == len(extra) == 24
    for row, meta in zip(rows, extra):
        assert row["name"] == meta["name"]
        truth = row["truth"]
        for key in ["woodbury", "plainwood"]:
            assert meta[key]["decision"] == (truth <= 0.98 * row["fixed"])
            assert meta[key]["lower"] <= truth + 1.0e-7 * max(truth, 1)
        cap = meta["upper"]
        if cap is not None:
            assert truth <= cap + 1.0e-7 * max(truth, 1)
        if meta["route"] == "upper":
            assert cap <= 0.98 * row["fixed"]
        if meta["route"] == "lower":
            assert row["arms"]["dual"]["lower"] > 0.98 * row["fixed"]
    v = score(rows)
    assert v == json.loads((d / "verdict.json").read_text())
    print("all extra checks and scorer replay OK; gate", v["pass"])


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
