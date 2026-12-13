#!/usr/bin/env python3
"""Independent checker for WMaxCDCL-PL answers (`dictionary` or VeriPB 2.3.0 WCNF proof)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GAMMA_ROOT = HERE.parents[2]
V2_HARNESS = GAMMA_ROOT / "projects/sixbit-v2/harness"
V3_SOLVER = HERE.parent / "solver"
sys.path.insert(0, str(V2_HARNESS))
sys.path.insert(0, str(V3_SOLVER))
from check_baseline import VERIPB2  # noqa: E402
from sixbit_v3_solver import verify_dict_w2  # noqa: E402


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    q = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out = Path(sys.argv[2])
    wall_s = float(sys.argv[3]) if len(sys.argv) > 3 else 300.0
    ans = json.loads((out / "answer.json").read_text(encoding="utf-8"))
    K = int(q["budget"])
    rule = q["rule"]
    res = {"accepted": False, "claim": ans.get("answer") is not None, "answer": ans.get("answer")}

    if ans.get("answer") == "yes":
        dp = out / "dictionary.json"
        if dp.exists():
            D = json.loads(dp.read_text(encoding="utf-8"))
            ok = isinstance(D, list) and len(D) <= K and verify_dict_w2(q["programs"], D, rule)
            res.update(accepted=ok, evidence="dictionary", dictionary_len=len(D))
    elif ans.get("answer") == "no":
        wcnf = out / "f.wcnf"
        pbp = out / "proof.pbp"
        if wcnf.exists() and pbp.exists():
            res["wcnf_sha256"] = sha256_file(wcnf)
            res["proof_bytes"] = pbp.stat().st_size
            # Skip slow sha256 on >2 GB proofs if near timeout; still hash <=2 GB proofs
            if res["proof_bytes"] <= 2 * (1 << 30):
                res["proof_sha256"] = sha256_file(pbp)
            else:
                res["proof_sha256"] = "skipped_gt_2gib"
            try:
                vp = subprocess.run(
                    [str(VERIPB2), "--wcnf", str(wcnf), str(pbp)],
                    capture_output=True,
                    text=True,
                    timeout=max(5.0, wall_s - 5.0),
                )
                txt = vp.stdout + "\n" + vp.stderr
                m = re.search(r"s VERIFIED BOUNDS (\d+) <= obj", txt)
                lb = int(m.group(1)) if m else None
                ok = (vp.returncode == 0 and "Verification succeeded" in txt and lb is not None and lb > K)
                res.update(accepted=ok, evidence="veripb2", verified_lb=lb, veripb_exit=vp.returncode)
            except subprocess.TimeoutExpired:
                res.update(accepted=False, evidence="veripb2_timeout")
    # Clean large formula/proof files after hashing to save scratch disk
    for fname in ("f.wcnf", "proof.pbp"):
        fp = out / fname
        if fp.exists():
            try:
                fp.unlink()
            except OSError:
                pass
    print(json.dumps(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
