"""Score completed programs on a supplied grid. Only trusted language modules run."""
import json
import os
import re
import runpy
import sys
import warnings
from hashlib import sha256
from itertools import product
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

LANG = Path(os.environ.get("ST14_GRAMMAR", Path(__file__).resolve().parents[1]
                           / "inkling_warp_v12" / "languages"))
GRID = tuple(product(range(-5, 13), repeat=2))
COUNTERS = ("ended", "tokens", "native_grammar", "native_grid", "pass_native",
            "alternate_grammar", "alternate_grid", "pass_alternate")


def language():
    # The translator imports read_cases.pin only for its standalone decoder.
    # Do not import that decoder, its dependencies, or any legacy case files.
    sem = SimpleNamespace(**runpy.run_path(str(LANG / "semantics.py")))
    with patch.dict(sys.modules, semantics=sem, read_cases=SimpleNamespace(pin=None)):
        translate = runpy.run_path(str(LANG / "translate.py"))["translate"]
    return sem, translate


def validate(prompts, keys, predictions):
    def require(condition):
        if not condition:
            raise ValueError

    require(type(prompts) is list and prompts and type(keys) is type(predictions) is dict)
    ids = set()
    for p in prompts:
        require(type(p) is dict and p.keys() == {"id", "name", "prompt", "family"})
        require(all(type(s) is str and s.strip() and s.encode() for s in p.values()))
        require(re.fullmatch(r"[a-zA-Z_][a-zA-Z_0-9]*", p["name"]))
        require(p["id"] not in ids)
        ids.add(p["id"])
    require(keys.keys() == ids == predictions.keys())
    for grid in keys.values():
        require(type(grid) is list and len(grid) == len(GRID) and all(type(x) is int for x in grid))
    for pred in predictions.values():
        require(type(pred) is dict and pred.keys() == {"text", "ended", "tokens"})
        require(type(pred["text"]) is str and type(pred["ended"]) is bool)
        require(type(pred["tokens"]) is int and 1 <= pred["tokens"] <= 96)


def evaluate(sem, name, text, answers):
    try:
        tree = sem.Grammar(text).program(name)
    except (ValueError, RecursionError):
        return False, 0
    matches = 0
    for (a, b), answer in zip(GRID, answers, strict=True):
        try:
            matches += sem.result(tree, {"a": a, "b": b}) == answer
        except (ValueError, RecursionError):
            pass  # Overflow or evaluation failure is a mismatch on this input.
    return True, matches


def grade(sem, translate, p, answers, pred):
    text, ended = pred["text"], pred["ended"]
    source = "unfinished"
    native = alternate = (False, 0)
    if ended:
        native = evaluate(sem, p["name"], text, answers)
        if native[0]:
            source, alternate = "native", native
        else:
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")  # Parser warnings can echo source.
                    source, converted = translate(text)
                alternate = evaluate(sem, p["name"], converted, answers)
            except (ValueError, SyntaxError, RecursionError, TypeError, OverflowError):
                source = "other"
    return dict(family=p["family"], source=source, ended=ended, tokens=pred["tokens"],
                sha_prompt=sha256(p["prompt"].encode()).hexdigest(),
                sha_text=sha256(text.encode()).hexdigest(),
                native_grammar=native[0], native_grid=native[1], pass_native=native[1] == len(GRID),
                alternate_grammar=alternate[0], alternate_grid=alternate[1],
                pass_alternate=alternate[1] == len(GRID))


def score(paths):
    if len(paths) != 3:
        raise ValueError
    sem, translate = language()
    inputs = dict(zip(("prompts", "keys", "predictions"), map(Path.read_bytes, paths), strict=True))
    prompts, keys, predictions = (sem.parsed(data.decode("utf-8")) for data in inputs.values())
    validate(prompts, keys, predictions)
    hashes = {name: sha256(data).hexdigest() for name, data in inputs.items()}
    for path in (Path(__file__), LANG / "semantics.py", LANG / "translate.py"):
        hashes[path.name] = sha256(path.read_bytes()).hexdigest()
    totals, families, items = {}, {}, {}
    for p in prompts:
        key = p["id"]
        row = items[key] = grade(sem, translate, p, keys[key], predictions[key])
        for counts in (totals, families.setdefault(p["family"], {})):
            counts["cases"] = counts.get("cases", 0) + 1
            for field in COUNTERS:
                counts[field] = counts.get(field, 0) + row[field]
    return dict(sha256=hashes, grid_size=len(GRID), totals=totals, families=families, items=items)


if __name__ == "__main__":
    try:
        report = score([Path(s) for s in sys.argv[1:]])
    except (OSError, ValueError, RecursionError):
        print('{"error":"invalid or unreadable scorer input"}')
        sys.exit(2)
    print(json.dumps(report, sort_keys=True, separators=(",", ":")))
