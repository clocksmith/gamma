from audit import stream, base, subset, verify, hashed
from pathlib import Path
import json
import sys

files = sys.argv[1:]
final = verify(files[-1], "decision")
allrows = [r for f in files for r in stream(f)]
items = json.loads(Path("decision.json").read_text())["dev"]
answers = subset(allrows, "answer")
assert len({(r["id"], r["arm"]) for r in answers}) == len(answers) == 56
assert len({r["hex"] for r in subset(allrows, "fit")}) == 1
a, b, ba = [subset(final, "move")[i]["hashes"] for i in (0, 2, 3)]
assert hashed(b) == Path("lift.sha").read_text().strip()
assert [m["hashes"] for m in subset(final, "move")] == [
    a,
    base,
    b,
    ba,
    b,
    base,
    a,
    base,
    b,
    ba,
    b,
    base,
]
assert subset(final, "reset")[0]["text"] == answers[0]["text"]
p = {(r["arm"], r["id"]): r["text"].strip() for r in answers}
results = {}
for arm in (
    "base",
    "examples",
    "classifier",
    "stack",
    "base-joint",
    "stack-joint",
    "serializer",
    "model-gate",
    "fixed-gate",
):
    decision = arm in ("base", "examples", "classifier", "stack")
    correct = []
    false_refusals = []
    missing_answered = []
    invalid = []
    ms = 0
    tokens = 0
    for r in items:
        i = r["id"]
        used = [arm]
        if arm.endswith("-gate"):
            model = arm == "model-gate"
            fields = r["record"]
            label = (
                p["base", i]
                if model
                else (
                    "YES"
                    if all(
                        type(fields.get(k)) is int for k in ("offset", "storedBytes")
                    )
                    else "NO"
                )
            )
            used = ["base"] if model else []
            if label == "YES":
                used.append("serializer")
            value = (
                p["serializer", i]
                if label == "YES"
                else "NO"
                if label == "NO"
                else "invalid"
            )
        else:
            value = p[arm, i]
        for entry in answers:
            if entry["id"] == i and entry["arm"] in used:
                ms += entry["ms"]
                tokens += entry["promptTokens"]
        if r["label"] == "YES" and value == "NO":
            false_refusals.append(i)
        if r["label"] == "NO" and value != "NO":
            missing_answered.append(i)
        if decision and value not in ("YES", "NO"):
            invalid.append(i)
        if value == r["label"] if decision else value == r["expected"]:
            correct.append(i)
    results[arm] = dict(
        correct=correct,
        missed_missing=missing_answered,
        false_refusals=false_refusals,
        invalid_labels=invalid,
        component_ms=round(ms, 2),
        prompt_tokens=tokens,
    )
b0 = results["base"]
other = results["classifier"]
passed = (
    len(b0["correct"]) < 8
    and len(other["correct"]) - len(b0["correct"]) >= 2
    and not set(other["false_refusals"]) - set(b0["false_refusals"])
)
print(
    json.dumps(
        dict(
            arms=results,
            decision_pass=passed,
            fit_ms=subset(final, "fit")[0]["ms"],
            program_bytes=len(bytes.fromhex(subset(final, "fit")[0]["hex"])),
            reset=True,
        ),
        indent=2,
    )
)
