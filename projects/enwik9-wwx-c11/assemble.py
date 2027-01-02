"""Recreate each standalone source from its two halves and check its recorded digest."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent


def read(path):
    return (ROOT / path).read_bytes()


def patched(path, delta):
    return subprocess.run(
        ["patch", "-s", "-f", "-o", "-", path], cwd=ROOT,
        input=read(delta), stdout=subprocess.PIPE, check=True,
    ).stdout


def assemble():
    common = read("wwx_beat_part1.c")
    fixed = patched("wwx_beat_part1.c", "codex/part1.patch")
    versions = {
        "gemini": (common, read("gemini/wwx_beat_part2.c")),
        "codex": (fixed, read("codex/wwx_beat_part2.c")),
        "xml-depth": (common, read("xml-depth/wwx_beat_part2.c")),
        "gemini-paste": (common, patched("gemini/wwx_beat_part2.c", "variants/gemini-paste.patch")),
        "two-layer": (fixed, read("two-layer/wwx_beat_part2.c")),
        "hybrid": (fixed, patched("two-layer/wwx_beat_part2.c", "hybrid/part2.patch")),
    }
    manifest = json.loads(read("sources.json"))
    if versions.keys() != manifest.keys():
        raise ValueError("Missing or unknown source")
    for name, (first, second) in versions.items():
        source = first + second
        row = manifest[name]
        if len(source) != row["bytes"] or hashlib.sha256(source).hexdigest() != row["sha256"]:
            raise ValueError(f"Source mismatch for {name}")
        dest = ROOT / "build" / name
        dest.mkdir(parents=True, exist_ok=True)
        (dest / "wwx_beat.c").write_bytes(source)
        if name == "codex":
            # Run the original verification script beside the two inputs it checks.
            (dest / "wwx_beat_part1.c").write_bytes(first)
            (dest / "wwx_beat_part2.c").write_bytes(second)
            (dest / "verify.py").write_bytes(read("codex/verify.py"))
        print(f"{name:14} {len(source):6} bytes  build/{name}/wwx_beat.c")


if __name__ == "__main__":
    assemble()
