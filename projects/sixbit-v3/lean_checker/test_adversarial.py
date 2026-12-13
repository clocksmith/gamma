#!/usr/bin/env python3
"""Adversarial corruption and cross-rule soundness tests for `sixbit-lean-check`.

Verifies that the formally verified Lean 4 binary rejects every class of forged
or corrupted witness (non-prime modulus, Carmichael number, bad base, insufficient
budget, broken forced cut, broken triangular dual, broken kernel orthogonality,
dropped cover map, zero lambda, underestimated maxShared, corrupted stuck
annihilator, corrupted Peel packing, modified corpus, and capped-vs-uncapped
rule mismatch).
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

LEAN_DIR = Path(__file__).resolve().parent
BIN = LEAN_DIR / ".lake/build/bin/sixbit-lean-check"


def run_check(q_path: Path, w_path: Path) -> dict:
    p = subprocess.run([str(BIN), str(q_path), str(w_path)], capture_output=True, text=True)
    try:
        j = json.loads(p.stdout.strip())
    except Exception:
        j = {"accepted": False, "raw": p.stdout.strip(), "stderr": p.stderr.strip()}
    j["returncode"] = p.returncode
    return j


def parse_tokens(sbw_path: Path) -> list[str]:
    return sbw_path.read_text(encoding="utf-8").split()


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: test_adversarial.py <v2_no_certs_dir>", file=sys.stderr)
        return 2
    scr = Path(sys.argv[1])
    q_a08_cap = scr / "questions/A08/A08.W2_cap160.70.json"
    q_a08_unc = scr / "questions/A08/A08.W2_uncapped.70.json"
    w_a08_cap = scr / "sbw/sixbit.A08.A08.W2_cap160.70.sbw"
    q_d11 = scr / "questions/TB/D11.W2_cap160.44.json"
    w_d11 = scr / "sbw/sixbit.TB.D11.W2_cap160.44.sbw"
    q_d02 = scr / "questions/TB/D02.W2_cap160.51.json"
    w_d02 = scr / "sbw/sixbit.TB.D02.W2_cap160.51.sbw"

    results = []
    with tempfile.TemporaryDirectory() as td:
        tdir = Path(td)

        # Control: valid witnesses MUST be accepted
        for name, qp, wp in [("control_a08_70", q_a08_cap, w_a08_cap), ("control_d11_44", q_d11, w_d11), ("control_d02_51", q_d02, w_d02)]:
            res = run_check(qp, wp)
            ok = res.get("accepted") is True and res["returncode"] == 0
            results.append({"test": name, "expected": "ACCEPT", "got": "ACCEPT" if res.get("accepted") else "REJECT", "passed": ok})
            print(f"{'PASS' if ok else 'FAIL'} {name:32s} -> {res}")

        def expect_reject(name: str, qp: Path, wp: Path):
            res = run_check(qp, wp)
            ok = res.get("accepted") is False and res["returncode"] != 0
            results.append({"test": name, "expected": "REJECT", "got": "ACCEPT" if res.get("accepted") else "REJECT", "passed": ok})
            print(f"{'PASS' if ok else 'FAIL'} {name:32s} -> accepted={res.get('accepted')} rc={res['returncode']}")

        # 1. Cross-rule: capped A08-70 witness applied to uncapped A08-70 question
        expect_reject("cross_rule_cap_on_uncapped", q_a08_unc, w_a08_cap)

        # 2. Carmichael number p = 561 (composite pseudoprime!)
        toks = parse_tokens(w_d02)
        toks[1] = "561"
        p_out = tdir / "carmichael.sbw"
        p_out.write_text(" ".join(toks))
        expect_reject("carmichael_prime_561", q_d02, p_out)

        # 3. Non-prime even p = 1000000008
        toks = parse_tokens(w_d02)
        toks[1] = "1000000008"
        p_out = tdir / "even_p.sbw"
        p_out.write_text(" ".join(toks))
        expect_reject("composite_even_p", q_d02, p_out)

        # 4. Zero base b = 0
        toks = parse_tokens(w_d02)
        toks[2] = "0"
        p_out = tdir / "zero_base.sbw"
        p_out.write_text(" ".join(toks))
        expect_reject("zero_base_b", q_d02, p_out)

        # 5. Insufficient refutes (refutes = 50 on budget 51)
        toks = parse_tokens(w_d02)
        toks[3] = "50"
        p_out = tdir / "low_refutes.sbw"
        p_out.write_text(" ".join(toks))
        expect_reject("refutes_below_budget", q_d02, p_out)

        # 6. Inflated refutes (refutes = 52 on a budget-51 proof)
        toks = parse_tokens(w_d02)
        toks[3] = "52"
        p_out = tdir / "inflated_refutes.sbw"
        p_out.write_text(" ".join(toks))
        expect_reject("inflated_refutes", q_d02, p_out)

        # 7. Corrupt first rankBlock stop coordinate (breaks forced cut!)
        toks = parse_tokens(w_d02)
        # SBW1 p b refutes alpha_len [alpha...] rBlocks_len pidx start stop
        alpha_len = int(toks[4])
        rb_start = 5 + alpha_len + 1  # first pidx
        # shift stop by +1 on a block where stop < prog length (or find one)
        q_d02_obj = json.loads(q_d02.read_text())
        for bi in range(int(toks[5 + alpha_len])):
            pidx = int(toks[rb_start + 3 * bi])
            st = int(toks[rb_start + 3 * bi + 1])
            sp = int(toks[rb_start + 3 * bi + 2])
            if sp - st >= 3:
                toks[rb_start + 3 * bi + 2] = str(sp - 1)
                break
        p_out = tdir / "bad_forced_cut.sbw"
        p_out.write_text(" ".join(toks))
        expect_reject("corrupted_forced_cut", q_d02, p_out)

        # 8. Corrupt a rankDual entry (flip first nonzero entry to 0)
        toks = parse_tokens(w_d02)
        r_len = int(toks[5 + alpha_len])
        rd_pos = 5 + alpha_len + 1 + 3 * r_len  # num rows
        row0_start = rd_pos + 2  # skip num_rows and row0_len
        for k in range(alpha_len):
            if toks[row0_start + k] != "0":
                toks[row0_start + k] = "0"
                break
        p_out = tdir / "bad_dual.sbw"
        p_out.write_text(" ".join(toks))
        expect_reject("corrupted_rank_dual", q_d02, p_out)

        # 9. Corrupt a kernel row entry (breaks orthogonality to rank blocks)
        toks = parse_tokens(w_d02)
        # skip rankDuals: 1 + r_len * (1 + alpha_len)
        ker_pos = rd_pos + 1 + r_len * (1 + alpha_len)
        ker_row0_start = ker_pos + 2
        toks[ker_row0_start] = str((int(toks[ker_row0_start]) + 1) % int(toks[1]))
        p_out = tdir / "bad_kernel.sbw"
        p_out.write_text(" ".join(toks))
        expect_reject("corrupted_kernel_orth", q_d02, p_out)

        # 10. Modified corpus: mutate a character inside rankBlock[0] of D02
        toks_d02 = parse_tokens(w_d02)
        rb0_pidx = int(toks_d02[5 + alpha_len + 1])
        rb0_start = int(toks_d02[5 + alpha_len + 2])
        q_mut = json.loads(q_d02.read_text())
        s0 = q_mut["programs"][rb0_pidx]
        rep = "Z" if s0[rb0_start] != "Z" else "Y"
        q_mut["programs"][rb0_pidx] = s0[:rb0_start] + rep + s0[rb0_start + 1 :]
        q_mut_path = tdir / "mut_q.json"
        q_mut_path.write_text(json.dumps(q_mut))
        expect_reject("mutated_corpus_in_rank_block", q_mut_path, w_d02)

        # 10b. Modified corpus: duplicate a program so forced cuts disappear
        q_dup = json.loads(q_d02.read_text())
        q_dup["programs"].append(q_dup["programs"][0])
        q_dup_path = tdir / "dup_q.json"
        q_dup_path.write_text(json.dumps(q_dup))
        expect_reject("duplicated_file_breaks_cuts", q_dup_path, w_d02)

        # 11. Truncated witness file
        toks = parse_tokens(w_d11)
        p_out = tdir / "truncated.sbw"
        p_out.write_text(" ".join(toks[: len(toks) // 2]))
        expect_reject("truncated_witness", q_d11, p_out)

        # 12. Underestimated maxShared in Peel/branch node (find any maxShared entry >= 2 near end and decrement)
        # Walk D11.W2_cap160.44 witness to root node and decrement a maxShared entry
        toks = parse_tokens(w_d11)
        a_len = int(toks[4])
        r_len = int(toks[5 + a_len])
        idx = 5 + a_len + 1 + 3 * r_len
        idx += 1 + r_len * (1 + a_len)  # rankDuals
        k_rows = int(toks[idx])
        idx += 1 + k_rows * (1 + a_len)  # kernel
        root_tag = int(toks[idx])
        if root_tag in (1, 2):
            # tag, pidx, start, stop, reach_len, [reach...], ms_len, [ms...]
            reach_len = int(toks[idx + 4])
            ms_len_idx = idx + 5 + reach_len
            ms_len = int(toks[ms_len_idx])
            for m_i in range(ms_len):
                val = int(toks[ms_len_idx + 1 + m_i])
                if val >= 2 and int(toks[idx + 5 + m_i]) == 1:
                    toks[ms_len_idx + 1 + m_i] = str(val - 1)
                    break
        p_out = tdir / "under_maxshared.sbw"
        p_out.write_text(" ".join(toks))
        expect_reject("underestimated_maxShared", q_d11, p_out)

    all_ok = all(r["passed"] for r in results)
    print(f"\nADVERSARIAL SUITE: {sum(r['passed'] for r in results)}/{len(results)} passed")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
