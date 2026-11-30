"""Check delivery artifacts, the fixed work budget, field accounting, and summary reproduction."""
import argparse
import json
from pathlib import Path

import score


def verify(out):
    def load(name):
        return json.loads((out / (name + ".json")).read_text())

    score.confirm(score.ROOT)
    panel = json.loads((score.ROOT / "panel/manifest.json").read_text())
    score.validate_manifest(panel)
    caps = score.CONTRACT["budgets_total_entries_including_escape"]
    splits = sorted(set(panel["splits"]) - {"train"})
    rows, zstd = load("observations"), load("zstd")
    have = [(r["stage"], r["split"], r["cap"]) for r in rows]
    expected = [(stage, split, cap) for stage in ("frozen", "adapted") for split in splits for cap in caps]
    if have != expected or load("summary") != score.summarize(rows, zstd):
        raise ValueError("missing row, result out of order or stale aggregation")
    plans = [load("models")["plans"], *load("adapted-plans")["batches"].values()]
    for cap_plans in plans:
        for cap in caps:
            for obj in ("tokens", "bytes"):
                s = cap_plans[str(cap)]["sixbit_" + obj]["metrics"]
                o = cap_plans[str(cap)]["ordinary_" + obj]["metrics"]
                for metric in ("proposals", "full_dp_calls"):
                    if s[metric] != o[metric]:
                        raise ValueError("unmatched search work")
    for row in rows:
        for arm in row["arms"].values():
            if arm["tokens"] != arm["escaped_bytes"] + arm["emitted_ids"]:
                raise ValueError("unit accounting")
            if 8 * arm["frame_bytes"] != arm["payload_bits"] + arm["file_padding_bits"]:
                raise ValueError("wire accounting")
            if arm["entries_including_escape"] > row["cap"]:
                raise ValueError("slot budget")
            if sum(r["frame_bytes"] for r in arm["by_repository"].values()) != arm["frame_bytes"]:
                raise ValueError("repository aggregation")
            for mode in ("installed", "standalone"):
                if arm[mode + "_bytes"] != sum(arm[k] for k in ("header_bytes", "directory_bytes", "frame_bytes", mode + "_dictionary_bytes")):
                    raise ValueError("archive accounting")
    print(f"{len(rows)} paired rows across {len(splits)} batches; exact aggregation and fit-work checks passed")


def compare_readback(out, reference):
    def read(root, name):
        return json.loads((root / (name + ".json")).read_bytes())

    if read(reference, "summary") != read(out, "summary"):
        raise ValueError("paired aggregate mismatch")
    fields = ("installed_sha256", "standalone_sha256", "by_repository", "tokens", "entries_including_escape")
    count = 0
    for original, repeat in zip(read(reference, "observations"), read(out, "observations"), strict=True):
        for name, arm in original["arms"].items():
            if any(arm[k] != repeat["arms"][name][k] for k in fields):
                raise ValueError(f"source readback mismatch: {repeat['split']} / {name}")
            count += 2
    original, repeat = read(reference, "rewrite"), read(out, "rewrite")
    if set(original) != set(repeat) or any(original[k]["rows"] != repeat[k]["rows"] for k in original):
        raise ValueError("rewrite or inverse-patch mismatch")
    rewrite_count = sum(len(v["rows"]) for v in repeat.values())
    print(f"Replayed {count} original-source archive hashes and {rewrite_count} rewrite cells.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=score.ROOT / "evidence")
    parser.add_argument("--compare-recorded", action="store_true", help="compare a complete fresh replay, including rewrites, against the recorded results")
    args = parser.parse_args()
    verify(args.out)
    if args.compare_recorded:
        if args.out.resolve() == (score.ROOT / "evidence").resolve():
            parser.error("--compare-recorded requires a separate --out directory")
        compare_readback(args.out, score.ROOT / "evidence")
