"""Independently score frozen 3x2 decomposition weights on the UCI writer-disjoint test split."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

ARMS = (
    "static_parent",
    "identity_reset", "identity_retain",
    "frozen_learned_reset", "frozen_learned_retain",
    "evolving_reset", "evolving_retain",
    "tuned_adam", "tuned_sgd", "tuned_lbfgs",
)
HOLDOUT_SHA = "07836c0c328e8b5b5ec9abe4549a6358ff30bcf10890a37a036af321d97923de"
DATA_SHA = "6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def summary(gains):
    """Exact sign test drops ties; CI uses the full 48-seed order statistics."""
    ordered = np.sort(gains)
    wins, losses = int(sum(gains > 0)), int(sum(gains < 0))
    n = wins + losses
    p = sum(math.comb(n, j) for j in range(wins, n + 1)) / (2 ** n)
    return dict(
        median=float(np.median(gains)),
        lower=float(ordered[15]),
        upper=float(ordered[32]),
        wins=wins,
        ties=48 - n,
        p_greater=p,
    )


def score(weights, holdout, test, ledger):
    if digest(holdout) != HOLDOUT_SHA or digest(test) != DATA_SHA:
        raise ValueError("Holdout manifest or UCI test split differs from its freeze.")
    seeds = json.loads(holdout.read_text())["seeds"]
    data = np.loadtxt(test, delimiter=",", dtype=np.int64)
    if len(seeds) != 48 or len(set(seeds)) != 48 or data.shape != (1797, 65):
        raise ValueError("Incomplete test panel.")
    x = np.column_stack((data[:, :64] / 16.0, np.ones(len(data))))
    y = data[:, 64]
    nll = {}
    with np.load(weights, allow_pickle=False) as submitted:
        if set(submitted.files) != {"seeds", *ARMS} or submitted["seeds"].tolist() != seeds:
            raise ValueError("Unmatched seeds or arms.")
        for arm in ARMS:
            w = submitted[arm]
            if w.dtype != np.float64 or w.shape != (48, 65, 10) or not np.isfinite(w).all():
                raise ValueError("Nonfinite or incomplete weights for " + arm)
            losses = []
            for matrix in w:
                z = x @ matrix
                z -= z.max(axis=1, keepdims=True)
                losses.append(np.mean(np.log(np.exp(z).sum(axis=1)) - z[np.arange(len(y)), y]))
            nll[arm] = np.array(losses)
    accounting = json.loads(ledger.read_text())
    if accounting["model_sha256"] != digest(weights):
        raise ValueError("Budget ledger does not describe these weights.")
    for arm in ARMS:
        budget = accounting["arm_budgets"][arm]
        if budget["prefix_example_gradients"] != 49152 or budget["fork_example_gradients"] != (
                0 if arm == "static_parent" else 73728):
            raise ValueError("Example gradient budget mismatch: " + arm)
    active = set(ARMS) - {"static_parent"}
    calibration = accounting["calibration_budgets"]
    if set(calibration) != active or any(v[1] != 4 * (73728 + 751) for v in calibration.values()):
        raise ValueError("Unmatched tuning budgets.")

    def rel_gain(reference, intervention):
        return (nll[reference] - nll[intervention]) / nll[reference]

    def contrast(reference, intervention):
        return summary(rel_gain(reference, intervention))

    def holm_family(ref_prefix, int_prefix):
        contrasts = {h: contrast(f"{ref_prefix}_{h}", f"{int_prefix}_{h}") for h in ("reset", "retain")}
        best, second = sorted(contrasts, key=lambda h: contrasts[h]["p_greater"])
        contrasts[best]["holm_p"] = min(1.0, 2 * contrasts[best]["p_greater"])
        contrasts[second]["holm_p"] = max(contrasts[best]["holm_p"], contrasts[second]["p_greater"])
        for c in contrasts.values():
            c["proposer_wins"] = c["holm_p"] <= 0.025 and c["median"] >= 0.02
        below = all(contrasts[h]["upper"] < 0.02 for h in ("reset", "retain"))
        above = all(contrasts[h]["lower"] > -0.02 for h in ("reset", "retain"))
        contrasts["upper_bounds_below_2pct"] = below
        contrasts["both_intervals_inside_2pct"] = below and above
        return contrasts

    def interaction(ref_prefix, int_prefix):
        return summary(rel_gain(f"{ref_prefix}_retain", f"{int_prefix}_retain")
                       - rel_gain(f"{ref_prefix}_reset", f"{int_prefix}_reset"))

    static = contrast("static_parent", "evolving_retain")
    return {
        "weights_sha256": digest(weights),
        "test_sha256": DATA_SHA,
        "holdout_sha256": HOLDOUT_SHA,
        "units": "fraction of paired reference NLL; positive favors intervention",
        "static_vs_evolving_retain": static,
        "identity_to_frozen_learned": holm_family("identity", "frozen_learned"),
        "frozen_learned_to_evolving": holm_family("frozen_learned", "evolving"),
        "identity_to_evolving": holm_family("identity", "evolving"),
        "history_effects": {
            arm: contrast(f"{arm}_reset", f"{arm}_retain")
            for arm in ("identity", "frozen_learned", "evolving")
        },
        "interactions": {
            "identity_to_frozen_learned": interaction("identity", "frozen_learned"),
            "frozen_learned_to_evolving": interaction("frozen_learned", "evolving"),
            "identity_to_evolving": interaction("identity", "evolving"),
        },
        "conventional_vs_evolving_retain": {
            k: contrast(k, "evolving_retain") for k in ARMS if k.startswith("tuned_")
        },
        "median_nll_by_arm": {k: float(np.median(v)) for k, v in nll.items()},
        "per_seed_nll": [
            {"seed": seed, **{k: float(v[i]) for k, v in nll.items()}}
            for i, seed in enumerate(seeds)
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("weights", "holdout", "test", "ledger", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    result = score(args.weights, args.holdout, args.test, args.ledger)
    with args.out.open("x") as output:
        json.dump(result, output, indent=2, allow_nan=False)
        output.write("\n")
