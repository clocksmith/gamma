"""Paired cold starts on exposed prefixes only. Reuse Hybrid's exact replay checks."""
import argparse
from pathlib import Path
import json
import sys
import tempfile
from build import variant

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "hybrid"))
import run

CASES = {
    1000000: "369b688978f649681136198fb96db14c1616756260c55fb4b65e9bc049552cad",
    10000000: "5985c81c39d927ae0e169625790ca4d9e7d1531270c8b09ad73176a375bb3d97",
}


def screen(data, directory, size=None, arm=None, forced=None):
    source = (run.BUILD / "wwx_beat.c").read_bytes()
    programs = {}
    for name, code in [("hybrid", source), ("folded", variant(source))]:
        run.BUILD = directory/name
        run.BUILD.mkdir()
        (run.BUILD/"wwx_beat.c").write_bytes(code)
        run.DIGEST = run.sha(code)
        print(json.dumps({"build": name}), flush=True)
        programs[name] = run.build(False)
    for length, digest in CASES.items():
        if size and size != length:
            continue
        src = data/f"enwik9_{length}.bin"
        if src.stat().st_size != length or run.sha(src.read_bytes()) != digest:
            raise ValueError("unexpected exposed input")
        for mode in ["raw", "wrt"]:
            for name in (["hybrid", "folded"] if mode == "raw" else ["folded", "hybrid"]):
                if (arm and name != arm) or (forced and mode != forced):
                    continue
                print(json.dumps({"arm": name}), flush=True)
                run.replay(programs[name], src, [mode])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_dir", type=Path)
    parser.add_argument("--size", type=int, choices=list(CASES))
    parser.add_argument("--arm", choices=["hybrid", "folded"])
    parser.add_argument("--mode", choices=["raw", "wrt"])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        screen(args.input_dir, Path(tmp), args.size, args.arm, args.mode)
