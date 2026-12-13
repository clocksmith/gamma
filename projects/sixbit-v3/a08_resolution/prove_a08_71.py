#!/usr/bin/env python3
"""Prove A08 W2_cap160 has no 71-entry dictionary (closing A08 cap160 from [71, 72]
to EXACT MINIMUM = 72!) using DAG-cut + Peel + Fractional LP Dual (`peel_frac_dual`).

Emits `a08_cap160_71.cert.json` (`bits-dag-peel/v1`) for formal verification in Lean 4!
"""
from __future__ import annotations

import json
import math
import sys
import time
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csc_matrix

GAMMA = Path("/Users/xyz/deco/gamma")
sys.path.insert(0, str(GAMMA / "projects/sixbit-v3/a08_resolution"))
sys.path.insert(0, str(GAMMA / "projects/algorithm_solver/literals/sixbit-peel-v1"))
import probe_a08_71 as P
import peel_solver as PS


def solve_fractional_dual(cov_sets: list[set[str]]) -> tuple[int, int, list[tuple[int, int]]]:
    """Compute an exact verified integer-scaled fractional packing dual `(lb, denom, [(occ_idx, weight)])`
    such that for EVERY word `w`, `Σ_{i : w in cov_sets[i]} weight_i <= denom`,
    giving certified lower bound `lb = ceil(sum(weights) / denom)`.
    """
    m = len(cov_sets)
    if m == 0:
        return 0, 1, []
    # Deduplicate rows (subsets of occ indices covered by each word)
    word_to_occs: dict[str, int] = defaultdict(int)
    for i, cs in enumerate(cov_sets):
        bit = 1 << i
        for w in cs:
            word_to_occs[w] |= bit
    uniq_masks = list(set(word_to_occs.values()))
    # Check for any uncovered occ (cov_sets[i] empty -> infinite bound!)
    for i, cs in enumerate(cov_sets):
        if not cs:
            return 10**9, 1, [(i, 10**9)]
    # Build LP: max sum(y) s.t. A y <= 1, 0 <= y <= 1
    rows, cols, data = [], [], []
    for ri, mask in enumerate(uniq_masks):
        tmp = mask
        while tmp:
            lsb = tmp & -tmp
            u = lsb.bit_length() - 1
            tmp ^= lsb
            rows.append(ri)
            cols.append(u)
            data.append(1.0)
    A_ub = csc_matrix((data, (rows, cols)), shape=(len(uniq_masks), m))
    res = linprog(-np.ones(m), A_ub=A_ub, b_ub=np.ones(len(uniq_masks)), bounds=(0.0, 1.0), method="highs")
    if not res.success:
        return 0, 1, []

    # Round solution to exact small-denominator rationals and verify against EVERY uniq_mask!
    for max_den in (1, 2, 6, 12, 60, 120):
        fracs = [Fraction(float(v)).limit_denominator(max_den) if v > 1e-7 else Fraction(0) for v in res.x]
        lcm = 1
        for f in fracs:
            lcm = math.lcm(lcm, f.denominator)
        wts = [int(f * lcm) for f in fracs]
        # Verify exact feasibility: max over all uniq_masks of sum(wts[u]) <= lcm
        max_lhs = 0
        for mask in uniq_masks:
            s = 0
            tmp = mask
            while tmp:
                lsb = tmp & -tmp
                u = lsb.bit_length() - 1
                tmp ^= lsb
                s += wts[u]
            if s > max_lhs:
                max_lhs = s
        if max_lhs == 0:
            continue
        # Scale denom = max(lcm, max_lhs) so EVERY constraint holds EXACTLY!
        denom = max(lcm, max_lhs)
        total_w = sum(wts)
        lb = (total_w + denom - 1) // denom
        if lb >= math.ceil(-res.fun - 1e-6):
            nz = [(i, wts[i]) for i in range(m) if wts[i] > 0]
            return lb, denom, nz
    return 0, 1, []


def prove_a08_71():
    t0 = time.perf_counter()
    scr = Path("/Users/xyz/.gemini/antigravity-cli/brain/9812d63b-8784-45d1-af4b-6b872a8182e7/scratch/v2_no_certs")
    a08_progs = json.loads((scr / "questions/A08/A08.W2_cap160.71.json").read_text())["programs"]
    ctx = P.Ctx(a08_progs, rule="W2_cap160")
    refutes = 71
    spare_root = refutes - ctx.rank  # 4
    print(f"Attacking A08 W2_cap160 budget {refutes} (rank={ctx.rank}, spare={spare_root})")

    nodes: list[dict] = []

    def best_dag_cut(sp):
        best = None
        for bi in range(len(ctx.blocks)):
            reach = P.dag_reachable_in_space(ctx, bi, sp)
            if not reach[-1]:
                dirs = P.dag_crossing_dirs(ctx, bi, reach, sp)
                if best is None or len(dirs) < len(best[0]):
                    best = (dirs, bi, reach)
                    if len(dirs) == 0:
                        break
        return best

    def build_sec_ctx(sp):
        s_out = {c for c in ctx.letters if any(PS.reduce_vec(ctx.phi_char[c], sp, ctx.prime))}
        s_in = sorted(c for c in ctx.letters if c not in s_out)
        b_in = [b for b in ctx.blocks if all(ch not in s_out for ch in b)]
        r_in, ker_in = PS.compute_rank_kernel(b_in, s_in, ctx.prime, ctx.base)
        d_in = len(ker_in)
        col_in = {c: i for i, c in enumerate(s_in)}
        phi_in_char = {c: tuple(row[col_in[c]] % ctx.prime for row in ker_in) for c in s_in}

        redP_all = [[PS.reduce_vec(pk, sp, ctx.prime) for pk in ctx.block_prefix[bi]] for bi in range(len(ctx.blocks))]
        eout_cache: dict[tuple[int, int], set[str]] = {}

        def get_eout_covers(bi: int, pos: int) -> set[str]:
            key = (bi, pos)
            if key not in eout_cache:
                b = ctx.blocks[bi]
                redP = redP_all[bi]
                mja = ctx.block_max_j[bi]
                n = len(b)
                pref_out = [0] * (n + 1)
                for k in range(n):
                    pref_out[k + 1] = pref_out[k] + (1 if b[k] in s_out else 0)
                covs: set[str] = set()
                for i in range(0, pos + 1):
                    mj = mja[i]
                    if mj <= pos:
                        continue
                    rpi = redP[i]
                    po_i = pref_out[i]
                    for j in range(max(pos + 1, i + 2), mj + 1):
                        if pref_out[j] == po_i or redP[j] != rpi:
                            continue
                        sub = b[i:j]
                        if sub not in ctx.whole:
                            covs.add(sub)
                eout_cache[key] = covs
            return eout_cache[key]

        pin_prefix: list[list[tuple[int, ...]]] = []
        for b in ctx.blocks:
            P_in = [(0,) * d_in]
            cur = [0] * d_in
            w = 1
            for ch in b:
                pc = phi_in_char.get(ch)
                if pc is not None:
                    for t in range(d_in):
                        if pc[t]:
                            cur[t] = (cur[t] + w * pc[t]) % ctx.prime
                w = (w * ctx.base) % ctx.prime
                P_in.append(tuple(cur))
            pin_prefix.append(P_in)

        inv_b = pow(ctx.base, ctx.prime - 2, ctx.prime)

        def ein_covers_and_dirs(bi: int, pos: int, phi_in_sp):
            b = ctx.blocks[bi]
            ch = b[pos]
            c_vec = phi_in_char[ch]
            if not any(PS.reduce_vec(c_vec, phi_in_sp, ctx.prime)):
                return True, set()
            dirs = {PS.canonical_extend(phi_in_sp, c_vec, ctx.prime)}
            n = len(b)
            seg_l = pos
            while seg_l > 0 and b[seg_l - 1] not in s_out:
                seg_l -= 1
            seg_r = pos + 1
            while seg_r < n and b[seg_r] not in s_out:
                seg_r += 1
            P_in = pin_prefix[bi]
            redP = [PS.reduce_vec(P_in[k], phi_in_sp, ctx.prime) for k in range(n + 1)]
            mja = ctx.block_max_j[bi]
            pow_inv = pow(inv_b, seg_l, ctx.prime)
            for i in range(seg_l, pos + 1):
                mj = min(seg_r, mja[i])
                if mj > pos:
                    rpi = redP[i]
                    for j in range(max(pos + 1, i + 2), mj + 1):
                        if b[i:j] in ctx.whole:
                            continue
                        if rpi == redP[j]:
                            return True, set()
                        diff = tuple(((P_in[j][t] - P_in[i][t]) * pow_inv) % ctx.prime for t in range(d_in))
                        dirs.add(PS.canonical_extend(phi_in_sp, diff, ctx.prime))
                pow_inv = (pow_inv * inv_b) % ctx.prime
            return False, dirs

        base_sout_occs = [(bi, pos) for bi, b in enumerate(ctx.blocks) for pos, ch in enumerate(b) if ch in s_out]
        free_in = [c for c in s_in if any(phi_in_char[c])]
        cand_in_occs = [(bi, pos) for bi, b in enumerate(ctx.blocks) for pos, ch in enumerate(b) if ch in free_in]
        dual_cache: dict[frozenset[tuple[int, int]], tuple[list[tuple[int, int]], int, int, list[tuple[int, int]]]] = {}

        def get_dual(f_out_extra: frozenset[tuple[int, int]]):
            if f_out_extra not in dual_cache:
                all_occs = list(base_sout_occs) + sorted(f_out_extra)
                cov_sets = [get_eout_covers(bi, pos) for bi, pos in all_occs]
                lb, denom, nz = solve_fractional_dual(cov_sets)
                dual_cache[f_out_extra] = (all_occs, lb, denom, nz)
            return dual_cache[f_out_extra]

        return {
            "s_out": s_out,
            "s_in": s_in,
            "r_in": r_in,
            "ker_in": ker_in,
            "d_in": d_in,
            "phi_in_char": phi_in_char,
            "get_eout_covers": get_eout_covers,
            "ein_covers_and_dirs": ein_covers_and_dirs,
            "cand_in_occs": cand_in_occs,
            "get_dual": get_dual,
        }

    peel_memo: dict[tuple, int | None] = {}

    def prove_peel(sp, sc, phi_in_sp, f_out_extra: frozenset[tuple[int, int]], depth: int = 0) -> int | None:
        key = (sp, phi_in_sp, f_out_extra)
        if key in peel_memo:
            return peel_memo[key]

        all_occs, lb_out, denom, nz = sc["get_dual"](f_out_extra)
        if sc["r_in"] + len(phi_in_sp) + lb_out > refutes:
            idx = len(nodes)
            if denom == 1 and all(wt == 1 for _, wt in nz):
                nodes.append({
                    "kind": "peel_dual",
                    "space": [list(r) for _, r in sp],
                    "spare": 0,
                    "phi_in": [list(r) for _, r in phi_in_sp],
                    "r_in": sc["r_in"],
                    "secondary_letters": sc["s_in"],
                    "secondary_kernel": sc["ker_in"],
                    "packing_occs": [[ctx.blocks[all_occs[i][0]], all_occs[i][1]] for i, _ in nz],
                })
            else:
                nodes.append({
                    "kind": "peel_frac_dual",
                    "space": [list(r) for _, r in sp],
                    "spare": 0,
                    "phi_in": [list(r) for _, r in phi_in_sp],
                    "r_in": sc["r_in"],
                    "secondary_letters": sc["s_in"],
                    "secondary_kernel": sc["ker_in"],
                    "denom": denom,
                    "weighted_occs": [[ctx.blocks[all_occs[i][0]], all_occs[i][1], wt] for i, wt in nz],
                })
            peel_memo[key] = idx
            return idx

        if depth >= 6:
            peel_memo[key] = None
            return None

        cands = []
        for bi, pos in sc["cand_in_occs"]:
            if (bi, pos) in f_out_extra:
                continue
            cov_in, in_dirs = sc["ein_covers_and_dirs"](bi, pos, phi_in_sp)
            if cov_in or not in_dirs or len(in_dirs) > 16:
                continue
            has_out = len(sc["get_eout_covers"](bi, pos)) > 0
            if not has_out:
                cands.append((0, len(in_dirs), bi, pos, in_dirs, False))
            else:
                _, new_lb, _, _ = sc["get_dual"](f_out_extra | {(bi, pos)})
                if new_lb > lb_out:
                    cands.append((1, len(in_dirs), bi, pos, in_dirs, True))
                elif depth <= 3:
                    # Also allow 2-step fractional triangle lift (e.g. adding (70, 536) + (77, 268) lifts LP from 7 -> 8 -> 8.5 -> ceil 9!)
                    cands.append((2, len(in_dirs), bi, pos, in_dirs, True))
        cands.sort(key=lambda x: (x[0], x[1]))

        seen_sig = set()
        for prio, n_dirs, bi, pos, in_dirs, has_out in cands:
            # Keep distinct positions when prio >= 1 because different positions have different E_out covers!
            sig = (has_out, frozenset(in_dirs)) if not has_out else (bi, pos)
            if sig in seen_sig:
                continue
            seen_sig.add(sig)
            out_idx = None
            if has_out:
                out_idx = prove_peel(sp, sc, phi_in_sp, f_out_extra | {(bi, pos)}, depth + 1)
                if out_idx is None:
                    continue
            in_idxs = []
            ok = True
            for dsp in sorted(in_dirs):
                cidx = prove_peel(sp, sc, dsp, f_out_extra, depth + 1)
                if cidx is None:
                    ok = False
                    break
                in_idxs.append(cidx)
            if ok:
                idx = len(nodes)
                nodes.append({
                    "kind": "peel_branch",
                    "space": [list(r) for _, r in sp],
                    "spare": 0,
                    "phi_in": [list(r) for _, r in phi_in_sp],
                    "block": ctx.blocks[bi],
                    "position": pos,
                    "in_children": in_idxs,
                    "out_child": out_idx,
                })
                peel_memo[key] = idx
                return idx

        peel_memo[key] = None
        return None

    outer_memo: dict[tuple, int | None] = {}

    def prove_outer(sp, spare: int) -> int | None:
        key = (sp, spare)
        if key in outer_memo:
            return outer_memo[key]
        bc = best_dag_cut(sp)
        if bc is not None:
            dirs, bi, reach = bc
            if spare == 0:
                idx = len(nodes)
                nodes.append({
                    "kind": "dag_stuck",
                    "space": [list(r) for _, r in sp],
                    "spare": 0,
                    "block": ctx.blocks[bi],
                    "reach": reach,
                })
                outer_memo[key] = idx
                return idx
            cidxs = []
            for csp in sorted(dirs):
                cidx = prove_outer(csp, spare - 1)
                if cidx is None:
                    outer_memo[key] = None
                    return None
                cidxs.append(cidx)
            idx = len(nodes)
            nodes.append({
                "kind": "dag_branch",
                "space": [list(r) for _, r in sp],
                "spare": spare,
                "block": ctx.blocks[bi],
                "reach": reach,
                "children": cidxs,
            })
            outer_memo[key] = idx
            return idx
        else:
            if spare > 0:
                outer_memo[key] = None
                return None
            sc = build_sec_ctx(sp)
            ts = time.perf_counter()
            print(f"  Entering Peel on 4D survivor: |S_in|={len(sc['s_in'])}, r_in={sc['r_in']}, d_in={sc['d_in']}, |S_out|={len(sc['s_out'])}...", flush=True)
            pidx = prove_peel(sp, sc, (), frozenset(), depth=0)
            print(f"    -> Peel result: {'PROVED (node ' + str(pidx) + ')' if pidx is not None else 'FAILED'} in {time.perf_counter()-ts:.2f}s", flush=True)
            outer_memo[key] = pidx
            return pidx

    root_idx = prove_outer((), spare_root)
    dt = time.perf_counter() - t0
    if root_idx is None:
        print(f"FAILED to prove A08 cap160 budget 71 in {dt:.2f}s")
        return 1

    remap: dict[int, int] = {}
    ordered: list[dict] = []

    def reorder(old_idx: int) -> int:
        if old_idx in remap:
            return remap[old_idx]
        new_idx = len(ordered)
        remap[old_idx] = new_idx
        nd = dict(nodes[old_idx])
        ordered.append(nd)
        if "children" in nd:
            nd["children"] = [reorder(c) for c in nd["children"]]
        if "in_children" in nd:
            nd["in_children"] = [reorder(c) for c in nd["in_children"]]
        if nd.get("out_child") is not None:
            nd["out_child"] = reorder(nd["out_child"])
        return new_idx

    reorder(root_idx)
    cert = {
        "schema": "bits-dag-peel/v1",
        "rule": "W2_cap160",
        "prime": ctx.prime,
        "base": ctx.base,
        "letters": ctx.letters,
        "kernel": ctx.kernel,
        "refutes": refutes,
        "lowerBound": refutes + 1,
        "nodes": ordered,
    }
    out_path = GAMMA / "projects/sixbit-v3/a08_resolution/a08_cap160_71.cert.json"
    out_path.write_text(json.dumps(cert), encoding="utf-8")
    print(f"\n*** PROVED A08 W2_cap160 > 71 (EXACT MIN = 72) in {dt:.2f}s! Nodes={len(ordered)}, bytes={out_path.stat().st_size} ***")
    return 0


if __name__ == "__main__":
    raise SystemExit(prove_a08_71())
