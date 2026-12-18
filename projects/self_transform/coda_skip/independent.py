"""Validate the paired experiment and score independently reconstructed votes."""

import json
import math
import sys


JOBS = {f"p{i:02d}" for i in range(1, 21)}
BASES = {f"{job}-{i:02d}" for job in JOBS for i in range(1, 13)}
ARMS = ("A", "N", "F0", "FC", "FD")
METHODS = ("local", "calibrated", "peer", *ARMS, "canonical", "canonical_A")
FIELDS = {"id", "gap", "C", "D", "peer_yes", "peer", "local", "selected", "accept"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique_object)


def read_json(path):
    with open(path, encoding="utf-8") as stream:
        return decode(stream.read())


def fields(obj, expected, where):
    require(type(obj) is dict and obj.keys() == set(expected),
            f"{where} has missing or unexpected keys")


def number(value):
    return type(value) in (float, int) and math.isfinite(value)


def vector(values, size, where):
    require(type(values) is list and len(values) == size and all(map(number, values)),
            f"{where} must contain {size} finite numbers")


def validate_model(model):
    fields(model, ("cal", "ask", "take"), "model")
    vector(model["cal"], 2, "cal")
    for name in ("ask", "take"):
        fields(model[name], ("0", "C", "D"), name)
        for key in model[name]:
            size = 4 + (4 if key != "0" else 0) + (1 if name == "take" else 0)
            vector(model[name][key], size, f"{name}.{key}")


def bits(obj, expected, where):
    fields(obj, expected, where)
    require(all(type(v) is int and v in (0, 1) for v in obj.values()),
            f"{where} must contain integer flags")


def validate_row(row, remaining, sign, line):
    fields(row, FIELDS, f"line {line}")
    name = row["id"]
    require(type(name) is str and name in remaining and name.endswith(sign),
            f"unexpected, repeated or misoriented ID on line {line}")
    remaining.remove(name)
    gap, probability = row["gap"], row["peer_yes"]
    require(number(gap), f"invalid gap for {name}")
    require(number(probability) and 0 <= probability <= 1, f"invalid peer_yes for {name}")
    for key in ("C", "D"):
        vector(row[key], 3, f"{name}.{key}")
    require(row["D"][2] == gap, f"D and final gap differ for {name}")
    for key, answer in (("peer", probability > 0.5), ("local", gap > 0)):
        require(type(row[key]) is int and row[key] == int(answer),
                f"{key} prediction mismatch for {name}")
    bits(row["selected"], ARMS, f"{name}.selected")
    bits(row["accept"], [k for k in ARMS if row["selected"][k]], f"{name}.accept")


def total(values):
    value = 0.0
    for x in values:
        value += x
    return value


def score(coefficients, features):
    require(len(coefficients) == len(features) + 1, "invalid regression dimension")
    result = coefficients[0] + total(w * x for w, x in zip(coefficients[1:], features))
    require(math.isfinite(result), "nonfinite regression score")
    return result


def entropy(p):
    if p == 0 or p == 1:
        return 0.0
    return -p * math.log(p) - (1 - p) * math.log(1 - p)


def features(row):
    u = math.tanh(row["gap"] / 2)
    side = 1 if row["gap"] > 0 else -1
    base = [u, abs(u), side]
    result = {"0": base}
    for key in ("C", "D"):
        margins = [math.tanh(g / 2) for g in row[key]]
        probabilities = [(1 + m) / 2 for m in margins]
        divergence = entropy(total(probabilities) / 3) - total(map(entropy, probabilities)) / 3
        result[key] = base + [side * m for m in margins] + [max(0.0, divergence)]
    return result


def reconstruct(batch, model):
    data = {r["id"]: features(r) for r in batch}
    ranks = {"A": {}, "N": {}, "F0": {}, "FC": {}, "FD": {}}
    for row in batch:
        name, gap = row["id"], row["gap"]
        ranks["A"][name] = abs(gap)
        ranks["N"][name] = (gap > 0, abs(gap))
        for key, inputs in data[name].items():
            ranks["F" + key][name] = -score(model["ask"][key], inputs)
    chosen = {arm: set(sorted(rank, key=lambda name: (rank[name], name))[:5])
              for arm, rank in ranks.items()}

    votes = {}
    for row in batch:
        name = row["id"]
        local, peer = int(row["gap"] > 0), int(row["peer_yes"] > 0.5)
        selected = {k: int(name in chosen[k]) for k in ARMS}
        require(row["selected"] == selected, f"selection mismatch for {name}")
        accepted = {}
        for arm in ARMS:
            if not selected[arm]:
                continue
            take = arm in ("A", "N") or peer == local
            if not take:
                key = arm[1]
                inputs = data[name][key] + [abs(2 * row["peer_yes"] - 1)]
                take = score(model["take"][key], inputs) > 0
            accepted[arm] = int(take)
        require(row["accept"] == accepted, f"adoption mismatch for {name}")
        calibrated = int(score(model["cal"], [data[name]["0"][0]]) > 0)
        votes[name] = {"local": local, "peer": peer, "calibrated": calibrated}
        for arm in ARMS:
            votes[name][arm] = peer if accepted.get(arm) else local
    return votes


def read_votes(path, model):
    votes = {}
    remaining = {base + sign for base in BASES for sign in "+-"}
    with open(path, encoding="utf-8") as stream:
        for round_index in range(12):
            order = None
            for sign in ("+-" if round_index % 2 == 0 else "-+"):
                batch = []
                for _ in range(20):
                    line = 481 - len(remaining)
                    raw = stream.readline()
                    require(raw, f"missing decision on line {line}")
                    row = decode(raw)
                    validate_row(row, remaining, sign, line)
                    batch.append(row)
                bases = [r["id"][:-1] for r in batch]
                require({base[:3] for base in bases} == JOBS, f"invalid jobs near line {line}")
                require(order is None or order == bases, f"misaligned pair near line {line}")
                order = bases
                votes.update(reconstruct(batch, model))
        require(not remaining and stream.readline() == "", "incorrect number of decisions")
    return votes


def summarize(labels, votes):
    result = {m: dict(positive=0, negative=0, correct=0, both=0, consistent=0,
                      repairs=0, losses=0) for m in METHODS}
    for base, label in labels.items():
        pos, neg = votes[base + "+"], votes[base + "-"]
        for method, source in (("canonical", "local"), ("canonical_A", "A")):
            pos[method] = pos[source]
            neg[method] = 1 - pos[source]
        truth = int(label == "Yes")
        baseline = (pos["local"] == truth, neg["local"] == 1 - truth)
        for method, counts in result.items():
            p, n = pos[method] == truth, neg[method] == 1 - truth
            counts["positive"] += p
            counts["negative"] += n
            counts["correct"] += p + n
            counts["both"] += p and n
            counts["consistent"] += pos[method] != neg[method]
            for before, after in zip(baseline, (p, n)):
                counts["repairs"] += after and not before
                counts["losses"] += before and not after
    return result


def main():
    require(len(sys.argv) == 4, "usage: independent.py LABELS.json MODEL.json DECISIONS.jsonl")
    labels = read_json(sys.argv[1])
    fields(labels, BASES, "labels")
    require(all(v in ("Yes", "No") for v in labels.values()), "invalid eligibility label")
    model = read_json(sys.argv[2])
    validate_model(model)
    votes = read_votes(sys.argv[3], model)
    print(json.dumps(summarize(labels, votes), allow_nan=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, ArithmeticError, RecursionError) as error:
        sys.exit(f"audit failed: {error}")
