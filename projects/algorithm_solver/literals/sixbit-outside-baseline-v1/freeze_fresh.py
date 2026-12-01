#!/usr/bin/env python3
"""Select unseen public file groups using only the sealed path and size rule."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import tarfile
import urllib.request

from matched_panel import PANEL, independent_rank

RELEASES = (
    ("p-limit", "6.2.0"), ("p-locate", "6.0.0"), ("find-up", "7.0.0"),
    ("ansi-regex", "6.1.0"), ("strip-json-comments", "5.0.1"), ("globby", "14.1.0"),
    ("fast-glob", "3.3.3"), ("picomatch", "4.0.2"), ("debug", "4.4.0"),
    ("wrap-ansi", "9.0.0"), ("kleur", "4.1.5"), ("pretty-format", "29.7.0"),
    ("colorette", "2.0.20"), ("jsonc-parser", "3.3.1"), ("fs-extra", "11.3.0"),
    ("undici", "6.21.1"),
)
BLOCKED = {"test", "tests", "__tests__", "coverage", "examples", "example", "benchmarks", "benchmark", "bench"}


def get(url):
    with urllib.request.urlopen(url, timeout=25) as response:
        return response.read()


def files(body, seen):
    chosen = []
    with tarfile.open(fileobj=io.BytesIO(body), mode="r:gz") as archive:
        for entry in sorted(archive.getmembers(), key=lambda item: item.name):
            path = PurePosixPath(entry.name)
            if not entry.isfile() or len(path.parts) < 2 or path.parts[0] != "package" or ".." in path.parts:
                continue
            if path.suffix not in {".js", ".mjs", ".cjs"} or ".min." in path.name or BLOCKED.intersection(path.parts):
                continue
            if not 200 <= entry.size <= 2400:
                continue
            original = archive.extractfile(entry).read()
            key = hashlib.sha256(original).hexdigest()
            if key in seen or any(key == f["sha256"] for f, _ in chosen):
                continue
            try:
                program = original.decode("utf-8", errors="strict")
            except UnicodeDecodeError:
                continue
            chosen.append(({"file": str(path), "bytes": len(original), "sha256": key}, program))
            if len(chosen) == 6:
                break
    return chosen


def freeze(out):
    seen = set()
    for name in ("instances-hard.json", "instances-ordinary.json"):
        historical = json.loads((PANEL / name).read_bytes())["corpora"]
        seen.update(f["sha256"] for c in historical.values() for f in c["files"])
    archive_manifest, corpora, decisions = [], {}, []
    for index, (package, version) in enumerate(RELEASES, 1):
        metadata = json.loads(get(f"https://registry.npmjs.org/{package}/{version}"))
        dist = metadata["dist"]
        if not dist["tarball"].startswith("https://registry.npmjs.org/"):
            raise ValueError("Unexpected package origin")
        raw = get(dist["tarball"])
        actual = "sha512-" + base64.b64encode(hashlib.sha512(raw).digest()).decode()
        if actual != dist["integrity"]:
            raise ValueError(f"Integrity mismatch for {package}")
        chosen = files(raw, seen)
        case_id = f"F{index:02d}"
        entry = {"id": case_id, "package": package, "version": version, "integrity": actual,
                 "license": metadata.get("license"), "tarball": dist["tarball"],
                 "files": [meta for meta, _ in chosen], "included": len(chosen) >= 2}
        archive_manifest.append(entry)
        if entry["included"]:
            programs = [program for _, program in chosen]
            alphabet = len(set("".join(programs)))
            entry["alphabet"] = alphabet
            entry["rank"] = independent_rank(programs)
            corpora[case_id] = {"programs": programs, "source": package}
            for k in (alphabet - 1, alphabet):
                decisions.append({"corpus_id": case_id, "decision_id": f"{case_id}@{k}", "budget_k": k})
    out.mkdir()
    (out / "fresh-manifest.json").write_text(json.dumps(archive_manifest, indent=2) + "\n")
    (out / "fresh-programs.json").write_text(json.dumps({"corpora": corpora, "decisions": decisions}, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    freeze(parser.parse_args().out)
