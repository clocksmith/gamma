"""Execute a frozen analytic sensitivity panel. This runner does not score it."""

import argparse
import hashlib
import json
import math
from collections import Counter
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pair(value):
    if not isinstance(value, list) or len(value) != 2:
        raise ValueError("expected a two-element array")
    if any(type(v) not in (int, float) or not math.isfinite(v) for v in value):
        raise ValueError("expected finite coordinates")
    return tuple(value)


def validate(cases):
    if len(cases) != 24 or len({c["id"] for c in cases}) != 24:
        raise ValueError("expected 24 distinct cases")
    if Counter(c["family"] for c in cases) != {"rotated": 12, "diagonal": 12}:
        raise ValueError("expected 12 cases in each family")
    for c in cases:
        if not isinstance(c["id"], str) or not c["id"].strip():
            raise ValueError("expected a nonempty string identifier")
        (a, b), (d, e) = map(pair, c["hessian"])
        if b != d:
            raise ValueError("expected a symmetric Hessian")
        radius = math.hypot(a - e, 2 * b)
        low, high = (a + e - radius) / 2, (a + e + radius) / 2
        if not (1 - 1e-9 <= low <= 1.5 + 1e-9 and 3 - 1e-9 <= high <= 4 + 1e-9):
            raise ValueError("Hessian spectrum is out of contract")
        if (c["family"] == "diagonal" and b != 0) or (c["family"] == "rotated" and abs(b) < 0.1):
            raise ValueError("Hessian is out of family")
        center, start = pair(c["center"]), pair(c["start"])
        if max(map(abs, center + start)) > 8 or not 1 <= math.dist(center, start) <= 4:
            raise ValueError("start or center is out of contract")


class Oracle:
    def __init__(self, case):
        self.center = pair(case["center"])
        (self.a, self.b), (_, self.d) = case["hessian"]
        self.gradient_calls = 0
        self.loss_calls = 0

    def quantities(self, x):
        u, v = x[0] - self.center[0], x[1] - self.center[1]
        return u, v, self.a * u + self.b * v, self.b * u + self.d * v

    def gradient(self, x):
        self.gradient_calls += 1
        return self.quantities(x)[2:]

    def loss(self, x):
        self.loss_calls += 1
        u, v, gu, gv = self.quantities(x)
        return 0.5 * (u * gu + v * gv)


def common_parent(case):
    oracle = Oracle(case)
    x = pair(case["start"])
    for _ in range(3):
        velocity = tuple(-0.1 * g for g in oracle.gradient(x))
        x = tuple(z + v for z, v in zip(x, velocity))
    state = {"x": x, "velocity": velocity}
    state_bytes = json.dumps(state, sort_keys=True, separators=(",", ":")).encode()
    return {
        "parent": state, "parent_digest": digest(state_bytes), "parent_loss": oracle.loss(x),
        "parent_gradient_calls": oracle.gradient_calls, "parent_loss_calls": oracle.loss_calls,
    }


def fork(case, state, newton, retain):
    oracle = Oracle(case)
    x = state["x"]
    gx, gy = oracle.gradient(x)
    if newton:
        (a, b), (_, d) = case["hessian"]
        det = a * d - b * b
        step = (-0.75 * (d * gx - b * gy) / det, -0.75 * (a * gy - b * gx) / det)
    else:
        step = (-0.1 * gx, -0.1 * gy)
    memory = state["velocity"] if retain else (0.0, 0.0)
    end = tuple(z + s + 0.5 * v for z, s, v in zip(x, step, memory))
    return {
        "x": end, "loss": oracle.loss(end), "gradient_calls": oracle.gradient_calls,
        "loss_calls": oracle.loss_calls,
    }


def run(case):
    parent = common_parent(case)
    for control in ("rule", "history_only"):
        cells = {}
        for label in ("fixed", "evolving"):
            for memory in ("reset", "retain"):
                cells[f"{label}_{memory}"] = fork(
                    case, parent["parent"], control == "rule" and label == "evolving",
                    memory == "retain",
                )
        yield {"id": case["id"], "family": case["family"], "control": control, **parent, "cells": cells}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    data = args.cases.read_bytes()
    panel = json.loads(data)
    if panel["schema"] != 1:
        raise ValueError("expected schema 1")
    validate(panel["cases"])
    rows = [r for c in panel["cases"] for r in run(c)]
    receipt = {
        "schema": 1, "cases_sha256": digest(data),
        "runner_sha256": digest(Path(__file__).read_bytes()), "rows": rows,
    }
    encoded = json.dumps(receipt, indent=2, allow_nan=False) + "\n"
    with args.receipt.open("x") as out:
        out.write(encoded)


if __name__ == "__main__":
    main()
