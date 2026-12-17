"""Offline referee. Put the trusted languages directory on PYTHONPATH to grade."""
import json
from pathlib import Path

_HERE = Path(__file__).resolve().parent
_GRID = tuple((a, b) for a in range(-5, 13) for b in range(-5, 13))
# Hand translations, independent of both the generated text and the interpreter.
_TRUTH = {
    "tally": ("D", lambda a, b: 2 * (a + b) if a < b else a - b + 3),
    "nudge": ("A", lambda a, b: a * b - 2 if a >= b else b - a),
    "span":  ("E", lambda a, b: a + 4 if a == b else (a - b) * (a - b)),
    "bump":  ("B", lambda a, b: 3 * a - b if a > b else a + b + 1),
    "blend": ("C", lambda a, b: a + 2 * b if a <= b else (a - b) * 4),
    "shift": ("E", lambda a, b: (a + 2) * b if a != b else b - 3),
    "roll":  ("C", lambda a, b: a - 2 * b if a > b else a * b + 5),
    "trim":  ("B", lambda a, b: (b - 1) * a if a < b else 2 * (a - b)),
}


def _load():
    rows = json.loads((_HERE / "requests.json").read_text(encoding="utf-8"))
    if sorted(row["name"] for row in rows) != sorted(_TRUTH):
        raise ValueError("Unexpected request names")
    index = {}
    for row in rows:
        key, name = row["id"], row["name"]
        if key in index:
            raise ValueError("Duplicate request id")
        action, f = _TRUTH[name]
        index[key] = name, action, tuple(f(a, b) for a, b in _GRID)
    return index


_INDEX = _load()


def answers():
    """Return fresh lists in file order with b varying fastest."""
    return [
        {"id": key, "action": action, "answers": list(values)}
        for key, (_, action, values) in _INDEX.items()
    ]


def grade(id, action, text, ended):
    """Check the action separately. Only completed raw functions are parsed."""
    import semantics

    score = dict(search=False, code=False, syntax=False, matches=0)
    if type(id) is not str or id not in _INDEX:
        return score
    name, expected, values = _INDEX[id]
    score["search"] = type(action) is str and action == expected
    if ended is not True or type(text) is not str:
        return score
    try:
        tree = semantics.Grammar(text).program(name)
    except (ValueError, RecursionError):
        return score
    score["syntax"] = True
    for (a, b), want in zip(_GRID, values, strict=True):
        try:
            got = semantics.result(tree, {"a": a, "b": b})
        except (ValueError, RecursionError):
            continue
        if type(got) is int and got == want:
            score["matches"] += 1
    score["code"] = score["matches"] == len(_GRID)
    return score


if __name__ == "__main__":
    payload = json.dumps(answers(), separators=(",", ":")) + "\n"
    (_HERE / "judge.json").write_text(payload, encoding="utf-8")
