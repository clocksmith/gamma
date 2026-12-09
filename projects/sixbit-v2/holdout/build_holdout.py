#!/usr/bin/env python3
"""Choose and extract the v2 unopened corpus. Run only after PROTOCOL.md is frozen.

Selection (frozen in PROTOCOL.md §4): the package is POOL[int(SHA-256(SEED_TEXT), 16) % len(POOL)],
computed from the pool text alone before any package is downloaded. Only the chosen package is fetched.
Its exact version is the npm `latest` dist-tag at fetch time; the tarball's sha512 integrity from
the registry is checked and recorded.

Group extraction uses only structural rules copied from sixbit-peel-v1/build_disjoint_suite.py:
files of 300..14,000 bytes with the package's source extensions (no dot-directories, node_modules,
dist, build); sliding windows of 5, 4, 6 then 3 files in each directory; 1,500..25,000 bytes in total;
nullity d = |alphabet| - rank >= 2; no file hash shared with any prior Six-Bit suite. Candidates are
ordered by SHA-256 of their joined file hashes (not by difficulty) and the first GROUPS with
total_bytes <= 14,000 are kept. Budgets are {r, r+1, r+2} below the alphabet size, under both the
160-byte cap and no cap. No solver or prover runs during selection.

    python3 -B build_holdout.py --select-only        print the chosen package and stop
    python3 -B build_holdout.py OUT.json             fetch, extract and write the suite
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import sys
import tarfile
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIT = HERE.parents[1] / "algorithm_solver/literals"
sys.path.insert(0, str(LIT / "sixbit-peel-v1"))

POOL = ["immer", "pino", "fastify", "mobx", "nanoid", "jotai", "valtio", "kysely",
        "ofetch", "radash", "remeda", "neverthrow", "ts-pattern", "drizzle-orm"]
SEED_TEXT = "sixbit-v2-holdout:" + ",".join(POOL)
EXTS = (".ts", ".js", ".mjs", ".cjs")
GROUPS = 6
SKIP = ("node_modules", "dist", "build", "vendor")


def choose():
    return POOL[int(hashlib.sha256(SEED_TEXT.encode()).hexdigest(), 16) % len(POOL)]


def fetch(pkg):
    meta = json.load(urllib.request.urlopen(f"https://registry.npmjs.org/{pkg}"))
    ver = meta["dist-tags"]["latest"]
    dist = meta["versions"][ver]["dist"]
    raw = urllib.request.urlopen(dist["tarball"]).read()
    algo, b64 = dist["integrity"].split("-", 1)
    if algo != "sha512" or hashlib.sha512(raw).digest() != base64.b64decode(b64):
        raise SystemExit("tarball integrity mismatch")
    return ver, dist["tarball"], dist["integrity"], hashlib.sha256(raw).hexdigest(), raw


def main():
    pkg = choose()
    if sys.argv[1:] == ["--select-only"]:
        print(json.dumps({"seed_text": SEED_TEXT, "chosen": pkg}))
        return
    from build_disjoint_suite import collect_prior_file_hashes, rank_summary
    prior = collect_prior_file_hashes()
    for extra in (LIT / "sixbit-peel-v1/instances-disjoint.json",):
        data = json.loads(extra.read_text())
        for row in (data.get("corpora") or {}).values():
            for prog in row.get("programs", []):
                prior.add(hashlib.sha256(prog.encode()).hexdigest())
    ver, url, integrity, tar_sha, raw = fetch(pkg)
    by_dir = {}
    with tarfile.open(fileobj=io.BytesIO(raw)) as tf:
        for m in sorted(tf.getmembers(), key=lambda m: m.name):
            if not m.isfile() or not m.name.endswith(EXTS):
                continue
            parts = m.name.split("/")[1:]
            if any(p.startswith(".") or p in SKIP for p in parts):
                continue
            data = tf.extractfile(m).read()
            if not 300 <= len(data) <= 14000:
                continue
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                continue
            fh = hashlib.sha256(data).hexdigest()
            if fh in prior:
                continue
            by_dir.setdefault("/".join(parts[:-1]), []).append(("/".join(parts), text, fh))
    cands, seen = [], set()
    for d in sorted(by_dir):
        fl = by_dir[d]
        for k in (5, 4, 6, 3):
            for i in range(len(fl) - k + 1):
                win = fl[i:i + k]
                texts = [x[1] for x in win]
                if len(set(texts)) != len(texts):
                    continue
                tot = sum(len(t.encode()) for t in texts)
                fset = frozenset(x[2] for x in win)
                if not 1500 <= tot <= 14000 or fset in seen:
                    continue
                seen.add(fset)
                r, alpha, nul = rank_summary(texts)
                if nul >= 2:
                    cands.append({"paths": [x[0] for x in win], "file_hashes": [x[2] for x in win],
                                  "total_bytes": tot, "rank": r, "alphabet": alpha, "nullity": nul,
                                  "programs": texts,
                                  "order_key": hashlib.sha256("".join(x[2] for x in win).encode()).hexdigest()})
    cands.sort(key=lambda c: c["order_key"])
    chosen, used = [], set()
    for c in cands:
        if used.isdisjoint(c["file_hashes"]):
            chosen.append(c)
            used.update(c["file_hashes"])
        if len(chosen) == GROUPS:
            break
    corpora = {}
    for i, c in enumerate(chosen):
        c["budgets"] = sorted({b for b in (c["rank"], c["rank"] + 1, c["rank"] + 2) if 1 <= b < c["alphabet"]})
        corpora[f"H{i + 1:02d}"] = c
    out = {"schema": "sixbit-v2-holdout/v1", "seed_text": SEED_TEXT, "chosen": pkg, "version": ver,
           "tarball": url, "integrity": integrity, "tarball_sha256": tar_sha, "candidates": len(cands),
           "rules": ["W2_cap160", "W2_uncapped"], "corpora": corpora}
    Path(sys.argv[1]).write_text(json.dumps(out, indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != "corpora"} | {
        "groups": {k: {"bytes": v["total_bytes"], "r": v["rank"], "a": v["alphabet"], "d": v["nullity"]}
                   for k, v in corpora.items()}}))


if __name__ == "__main__":
    main()
