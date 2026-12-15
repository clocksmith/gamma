"""Synthetic CLI checks. Use the same ST14_GRAMMAR as score.py."""
import json
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
native = "fn delta(a,b) { return a-b; }"
texts = {
    "raw": native,
    "reverse": native.replace("a-b", "b-a"),
    "name": native.replace("delta", "other"),
    "short": native,
    "python": "def delta(a,b): return a-b",
    "scheme": "(define (delta a b) (if (= a b) 0 (- a b)))",
    "fence": "```lang\n" + native + "\n```",
    "call": "def delta(a,b): return untrusted(a,b)",
    "overflow": "fn delta(a,b){ if (a==12){return 99999999*99;} return a-b; }",
}
prompts = [dict(id=k, name="delta", family="plain" if i < 4 else "extra",
                prompt="synthetic secret " + k) for i, k in enumerate(texts)]
grid = [a-b for a in range(-5, 13) for b in range(-5, 13)]
keys = {k: grid for k in texts}
preds = {k: dict(text=t, ended=k != "short", tokens=96) for k, t in texts.items()}


def run(*values, valid=False):
    with TemporaryDirectory(dir=HERE) as tmp:
        paths = [Path(tmp) / f"{i}.json" for i in range(3)]
        for path, data in zip(paths, values, strict=True):
            path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        r = subprocess.run([sys.executable, "-B", HERE / "score.py", *paths],
                           capture_output=True, text=True, check=False)
        assert r.returncode == (0 if valid else 2) and not r.stderr, r
        assert "synthetic secret" not in r.stdout and all(t not in r.stdout for t in texts.values())
        out = json.loads(r.stdout)
        if valid:
            for key, path in zip(("prompts", "keys", "predictions"), paths):
                assert out["sha256"][key] == sha256(path.read_bytes()).hexdigest()
        else:
            assert set(out) == {"error"}
        return out


report = run(prompts, keys, preds, valid=True)
items = report["items"]
assert report["totals"]["pass_native"] == report["families"]["plain"]["pass_native"] == 1
assert report["totals"]["pass_alternate"] == 4
assert report["families"]["extra"]["pass_alternate"] == 3
assert items["raw"]["pass_native"] and items["reverse"]["native_grid"] == 18
assert items["overflow"]["native_grid"] == 306
assert not any(items[k]["alternate_grammar"] for k in ("short", "call", "name"))
assert all(items[k]["source"] == k for k in ("python", "scheme"))
assert items["fence"]["pass_alternate"] and not items["fence"]["pass_native"]
assert items["raw"]["sha_text"] == sha256(native.encode()).hexdigest()
assert items["raw"]["sha_prompt"] == sha256(prompts[0]["prompt"].encode()).hexdigest()
run(prompts + prompts[:1], keys, preds)
run(prompts, dict(keys, extra=grid), preds)
run(prompts, keys, {k: v for k, v in preds.items() if k != "raw"})
run(prompts, dict(keys, raw=grid[:-1]), preds)
run(prompts, dict(keys, raw=[False] + grid[1:]), preds)
run(prompts, '{"raw":[],' + json.dumps(keys)[1:], preds)
run(prompts, keys, dict(preds, raw=dict(preds["raw"], tokens=97)))
run(prompts, keys, dict(preds, raw=dict(preds["raw"], ended=1)))
print("Passed 9 synthetic cases and 8 invalid-input checks.")
