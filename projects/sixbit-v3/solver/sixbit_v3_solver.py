#!/usr/bin/env python3
"""Six-Bit v3 Solver (`Peel-DAG + Fractional LP Dual + Subspace-Guided Primal`).

General-purpose solver for Shared Dictionary Capacity under W2_cap160 and W2_uncapped:
  - Stage 0: Multi-field forced-block rank check (p=10^9+7 b=2, p=998244353 b=3, p=3 b=2).
  - Stage 1: Fast trivial/alphabet primal + Peel-DAG outer search with exact in-span
             reachability cuts (`dag_stuck`, `dag_branch`), feeding surviving `spare=0`
             subspaces simultaneously into:
               (a) Peel with verified Fractional LP Duals (`peel_dual`, `peel_frac_dual`)
                   and secondary `peel_branch` recursion;
               (b) Subspace-Guided Primal (`S_in + min E_out set cover` via exact B&B / HiGHS).
  - Stage 2: Fallback primal search (v1/v2 ranked primal constructor) if time remains.

Emits standard Six-Bit output directory (`answer.json`, `certificate.json` or `dictionary.json`)
compatible with `compile_witness.py` + formally verified Lean 4 checker `sixbit-lean-check`.

Usage:
  python3 sixbit_v3_solver.py <question.json> <out_dir> [--timeout 300]
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
from typing import Any

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
from scipy.sparse import csc_matrix

# Optional fallback primal from v1/v2 (read-only import)
GAMMA_ROOT = Path(__file__).resolve().parents[3]
V1_LIT = GAMMA_ROOT / "projects/algorithm_solver/literals"
V2_HARNESS = GAMMA_ROOT / "projects/sixbit-v2/harness"


# ---------------------------------------------------------------------------
# Self-contained W2 forced blocks, SA+LCP, finite-field RREF, and dict check
# ---------------------------------------------------------------------------

def forced_blocks_w2(programs: list[str]) -> list[str]:
    pairs: dict[str, set[int]] = {}
    for pi, text in enumerate(programs):
        for i in range(len(text) - 1):
            pairs.setdefault(text[i : i + 2], set()).add(pi)
    blocks: set[str] = set()
    for text in programs:
        start = 0
        for i in range(len(text) - 1):
            if len(pairs[text[i : i + 2]]) < 2:
                blocks.add(text[start : i + 1])
                start = i + 1
        blocks.add(text[start:])
    return sorted(blocks)


def rref_rows(vectors: list[list[int]], p: int) -> dict[int, list[int]]:
    basis: dict[int, list[int]] = {}
    for raw in vectors:
        v = [x % p for x in raw]
        for piv, row in basis.items():
            vp = v[piv]
            if vp:
                v = [(a - vp * b) % p for a, b in zip(v, row)]
        piv = next((j for j, x in enumerate(v) if x), None)
        if piv is None:
            continue
        inv = pow(v[piv], p - 2, p)
        v = [(x * inv) % p for x in v]
        for other, row in list(basis.items()):
            ro = row[piv]
            if ro:
                basis[other] = [(a - ro * b) % p for a, b in zip(row, v)]
        basis[piv] = v
    return basis


def compute_rank_kernel(blocks: list[str], letters: list[str], p: int, b: int) -> tuple[int, list[list[int]]]:
    col = {c: i for i, c in enumerate(letters)}
    m = len(letters)
    bvecs: list[list[int]] = []
    for blk in blocks:
        if not blk:
            continue
        v = [0] * m
        w = 1
        for ch in blk:
            v[col[ch]] = (v[col[ch]] + w) % p
            w = (w * b) % p
        bvecs.append(v)
    rr = rref_rows(bvecs, p)
    ker: list[list[int]] = []
    for fc in range(m):
        if fc in rr:
            continue
        z = [0] * m
        z[fc] = 1
        for piv, row in rr.items():
            if row[fc]:
                z[piv] = (p - row[fc]) % p
        ker.append(z)
    return len(rr), ker


def reduce_vec(vec: tuple[int, ...] | list[int], space: tuple[tuple[int, tuple[int, ...]], ...], p: int) -> tuple[int, ...]:
    v = [x % p for x in vec]
    for piv, row in space:
        vp = v[piv]
        if vp:
            v = [(a - vp * b) % p for a, b in zip(v, row)]
    return tuple(v)


def canonical_extend(space: tuple[tuple[int, tuple[int, ...]], ...], vec: tuple[int, ...] | list[int], p: int) -> tuple[tuple[int, tuple[int, ...]], ...]:
    v = list(reduce_vec(vec, space, p))
    piv = next((j for j, x in enumerate(v) if x), None)
    if piv is None:
        return space
    inv = pow(v[piv], p - 2, p)
    vt = tuple((x * inv) % p for x in v)
    out: list[tuple[int, tuple[int, ...]]] = []
    for other, row in space:
        ro = row[piv]
        if ro:
            row = tuple((a - ro * b) % p for a, b in zip(row, vt))
        out.append((other, row))
    out.append((piv, vt))
    out.sort(key=lambda item: item[0])
    return tuple(out)


def shared_max_lengths_w2(programs: list[str], byte_cap: int | None) -> list[list[int]]:
    arr: list[int] = []
    owner: list[int] = []
    offsets: list[int] = []
    for pid, prog in enumerate(programs):
        offsets.append(len(arr))
        for ch in prog:
            arr.append(ord(ch))
            owner.append(pid)
        arr.append(-1 - pid)
        owner.append(pid)
    n = len(arr)
    if n == 0:
        return [[] for _ in programs]
    uniq = sorted(set(arr))
    cmap = {v: i for i, v in enumerate(uniq)}
    rk = [cmap[v] for v in arr]
    sa = list(range(n))
    step = 1
    while step < n:
        sa.sort(key=lambda i: (rk[i], rk[i + step] if i + step < n else -1))
        tmp = [0] * n
        for idx in range(1, n):
            a, b = sa[idx - 1], sa[idx]
            pa = (rk[a], rk[a + step] if a + step < n else -1)
            pb = (rk[b], rk[b + step] if b + step < n else -1)
            tmp[b] = tmp[a] + (1 if pb != pa else 0)
        rk = tmp
        if rk[sa[-1]] == n - 1:
            break
        step <<= 1
    lcp = [0] * n
    h = 0
    for i in range(n):
        r = rk[i]
        if r > 0:
            j = sa[r - 1]
            while i + h < n and j + h < n and arr[i + h] == arr[j + h] and arr[i + h] >= 0:
                h += 1
            lcp[r] = h
            if h > 0:
                h -= 1
    left_diff = [0] * n
    for pos in range(1, n):
        if owner[sa[pos]] != owner[sa[pos - 1]]:
            left_diff[pos] = lcp[pos]
        else:
            left_diff[pos] = min(left_diff[pos - 1], lcp[pos])
    right_diff = [0] * n
    for pos in range(n - 2, -1, -1):
        if owner[sa[pos]] != owner[sa[pos + 1]]:
            right_diff[pos] = lcp[pos + 1]
        else:
            right_diff[pos] = min(right_diff[pos + 1], lcp[pos + 1])

    out: list[list[int]] = []
    for pid, prog in enumerate(programs):
        base_off = offsets[pid]
        plen = len(prog)
        row = [0] * plen
        for i in range(plen):
            pos = rk[base_off + i]
            sc = max(left_diff[pos], right_diff[pos])
            if sc > plen - i:
                sc = plen - i
            if byte_cap is not None and sc > 0:
                b_bytes = 0
                j = i
                lim = i + sc
                while j < lim:
                    cb = len(prog[j].encode("utf-8"))
                    if b_bytes + cb > byte_cap:
                        break
                    b_bytes += cb
                    j += 1
                sc = j - i
            row[i] = sc
        out.append(row)
    return out


def verify_dict_w2(programs: list[str], d: list[str], rule: str) -> bool:
    if not d or len(set(d)) != len(d):
        return False
    whole = set(programs)
    byte_cap = 160 if rule == "W2_cap160" else None
    for t in d:
        if not t or t in whole:
            return False
        if byte_cap is not None and len(t.encode("utf-8")) > byte_cap:
            return False
        if len(t) > 1 and sum(1 for p in programs if t in p) < 2:
            return False
    by_first: dict[str, list[str]] = defaultdict(list)
    for t in d:
        by_first[t[0]].append(t)
    for p in programs:
        n = len(p)
        reach = [False] * (n + 1)
        reach[0] = True
        for i in range(n):
            if not reach[i]:
                continue
            for t in by_first.get(p[i], ()):
                j = i + len(t)
                if j <= n and not reach[j] and p[i:j] == t:
                    reach[j] = True
        if not reach[n]:
            return False
    return True


# ---------------------------------------------------------------------------
# Fractional LP Dual & Subspace-Guided Primal Set Cover
# ---------------------------------------------------------------------------

def solve_fractional_dual(cov_sets: list[set[str]]) -> tuple[int, int, list[tuple[int, int]]]:
    """Compute exact verified integer-scaled fractional packing dual `(lb, denom, [(occ_idx, wt)])`."""
    m = len(cov_sets)
    if m == 0:
        return 0, 1, []
    for i, cs in enumerate(cov_sets):
        if not cs:
            return 10**9, 1, [(i, 10**9)]
    word_to_occs: dict[str, int] = defaultdict(int)
    for i, cs in enumerate(cov_sets):
        bit = 1 << i
        for w in cs:
            word_to_occs[w] |= bit
    uniq_masks = list(set(word_to_occs.values()))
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

    best = (0, 1, [])
    target_lb = math.ceil(-res.fun - 1e-6)
    for max_den in (1, 2, 6, 12, 60, 120):
        fracs = [Fraction(float(v)).limit_denominator(max_den) if v > 1e-7 else Fraction(0) for v in res.x]
        lcm = 1
        for f in fracs:
            lcm = math.lcm(lcm, f.denominator)
        if lcm > 10_000:
            continue
        wts = [int(f * lcm) for f in fracs]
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
        denom = max(lcm, max_lhs)
        total_w = sum(wts)
        lb = (total_w + denom - 1) // denom
        if lb > best[0]:
            nz = [(i, wts[i]) for i in range(m) if wts[i] > 0]
            best = (lb, denom, nz)
        if lb >= target_lb:
            break
    return best


def solve_eout_set_cover_milp(
    occs_count: int,
    eout_masks: dict[str, int],
    max_k: int,
    time_limit: float = 2.0,
) -> list[str] | None:
    """Solve minimum set cover of `occs_count` positions using `eout_masks` via SciPy HiGHS MILP."""
    if occs_count == 0:
        return []
    if max_k <= 0 or not eout_masks:
        return None
    # Deduplicate by bitmask (keep shortest string per mask)
    best_by_mask: dict[int, str] = {}
    for w, m in eout_masks.items():
        if m == 0:
            continue
        if m not in best_by_mask or len(w) < len(best_by_mask[m]):
            best_by_mask[m] = w
    # Prune strictly dominated masks when small enough
    items = list(best_by_mask.items())
    if len(items) <= 2000:
        nd = []
        for i, (mi, wi) in enumerate(items):
            if any(i != j and (mi & mj) == mi for j, (mj, _) in enumerate(items)):
                continue
            nd.append((mi, wi))
        items = nd
    # Check full union cover
    union_m = 0
    for m, _ in items:
        union_m |= m
    if union_m != (1 << occs_count) - 1:
        return None
    n_vars = len(items)
    rows, cols, data = [], [], []
    for j, (m, _) in enumerate(items):
        tmp = m
        while tmp:
            lsb = tmp & -tmp
            u = lsb.bit_length() - 1
            tmp ^= lsb
            rows.append(u)
            cols.append(j)
            data.append(1.0)
    A = csc_matrix((data, (rows, cols)), shape=(occs_count, n_vars))
    c = np.ones(n_vars)
    integrality = np.ones(n_vars)
    bounds = Bounds(0, 1)
    constraints = LinearConstraint(A, np.ones(occs_count), np.full(occs_count, np.inf))
    res = milp(c=c, integrality=integrality, bounds=bounds, constraints=constraints, options={"time_limit": time_limit})
    if res.success and res.x is not None:
        chosen = [items[j][1] for j in range(n_vars) if res.x[j] > 0.5]
        if len(chosen) <= max_k:
            return chosen
    return None


# ---------------------------------------------------------------------------
# Core Six-Bit v3 Context & Peel-DAG Prover + Subspace-Guided Primal
# ---------------------------------------------------------------------------

class PeelDAGContext:
    def __init__(
        self,
        programs: list[str],
        rule: str,
        prime: int = 1_000_000_007,
        base: int = 2,
        alpha_filter: set[str] | None = None,
    ):
        self.programs = programs
        self.rule = rule
        self.byte_cap = 160 if rule == "W2_cap160" else None
        self.prime = prime
        self.base = base
        self.whole = set(programs)
        all_blocks = forced_blocks_w2(programs)
        if alpha_filter is not None:
            self.letters = sorted(alpha_filter)
            self.blocks = [blk for blk in all_blocks if all(ch in alpha_filter for ch in blk)]
        else:
            self.letters = sorted(set("".join(programs)))
            self.blocks = all_blocks
        self.col = {c: i for i, c in enumerate(self.letters)}
        self.rank, self.kernel = compute_rank_kernel(self.blocks, self.letters, prime, base)
        self.d = len(self.kernel)
        self.phi_char = {c: tuple(row[self.col[c]] % prime for row in self.kernel) for c in self.letters}
        wit = shared_max_lengths_w2(programs, byte_cap=self.byte_cap)
        self.block_max_j: list[list[int]] = []
        self.block_prefix: list[list[tuple[int, ...]]] = []
        for b in self.blocks:
            n = len(b)
            pi, off = next((pi, pr.find(b)) for pi, pr in enumerate(programs) if b in pr)
            wrow = wit[pi]
            self.block_max_j.append([min(n, i + wrow[off + i]) for i in range(n)])
            P = [(0,) * self.d]
            cur = [0] * self.d
            w = 1
            for ch in b:
                pc = self.phi_char[ch]
                if any(pc):
                    for t in range(self.d):
                        if pc[t]:
                            cur[t] = (cur[t] + w * pc[t]) % prime
                w = (w * base) % prime
                P.append(tuple(cur))
            self.block_prefix.append(P)
        self.inv_b = pow(base, prime - 2, prime)

    def dag_reachable(self, bi: int, sp: tuple) -> list[bool]:
        b = self.blocks[bi]
        n = len(b)
        P = self.block_prefix[bi]
        redP = [reduce_vec(pk, sp, self.prime) for pk in P]
        mja = self.block_max_j[bi]
        reach = [False] * (n + 1)
        reach[0] = True
        for i in range(n):
            if not reach[i]:
                continue
            if not any(reduce_vec(self.phi_char[b[i]], sp, self.prime)) and b[i] not in self.whole:
                reach[i + 1] = True
            mj = mja[i]
            rpi = redP[i]
            for j in range(i + 2, mj + 1):
                if not reach[j] and redP[j] == rpi and b[i:j] not in self.whole:
                    reach[j] = True
        return reach

    def dag_crossing_dirs(self, bi: int, reach: list[bool], sp: tuple) -> set[tuple]:
        b = self.blocks[bi]
        n = len(b)
        P = self.block_prefix[bi]
        mja = self.block_max_j[bi]
        dirs: set[tuple] = set()
        pow_inv = 1
        for i in range(n):
            if reach[i]:
                if not reach[i + 1] and b[i] not in self.whole:
                    dirs.add(canonical_extend(sp, self.phi_char[b[i]], self.prime))
                mj = mja[i]
                for j in range(i + 2, mj + 1):
                    if not reach[j] and b[i:j] not in self.whole:
                        diff = tuple(((P[j][t] - P[i][t]) * pow_inv) % self.prime for t in range(self.d))
                        dirs.add(canonical_extend(sp, diff, self.prime))
            pow_inv = (pow_inv * self.inv_b) % self.prime
        return dirs

    def best_dag_cut(self, sp: tuple, deadline: float):
        best = None
        for bi in range(len(self.blocks)):
            if time.perf_counter() > deadline:
                return "TIMEOUT"
            reach = self.dag_reachable(bi, sp)
            if not reach[-1]:
                dirs = self.dag_crossing_dirs(bi, reach, sp)
                if best is None or len(dirs) < len(best[0]):
                    best = (dirs, bi, reach)
                    if len(dirs) <= 1:
                        break
        return best


def try_subspace_primal(ctx: PeelDAGContext, sp: tuple, budget: int, deadline: float) -> list[str] | None:
    """Try to construct a valid W2 dictionary of size <= budget inside subspace `sp` via S_in + min E_out cover."""
    s_out = {c for c in ctx.letters if any(reduce_vec(ctx.phi_char[c], sp, ctx.prime))}
    s_in = sorted(c for c in ctx.letters if c not in s_out)
    if any(c in ctx.whole for c in s_in):
        return None
    rem_k = budget - len(s_in)
    if rem_k < 0:
        return None
    if not s_out:
        if verify_dict_w2(ctx.programs, s_in, ctx.rule):
            return s_in
        return None
    occs = [(bi, pos) for bi, b in enumerate(ctx.blocks) for pos, ch in enumerate(b) if ch in s_out]
    if len(occs) > 400:
        return None
    occ_idx = {o: i for i, o in enumerate(occs)}
    eout_masks: dict[str, int] = defaultdict(int)
    for bi, b in enumerate(ctx.blocks):
        if time.perf_counter() > deadline:
            return None
        redP = [reduce_vec(pk, sp, ctx.prime) for pk in ctx.block_prefix[bi]]
        mja = ctx.block_max_j[bi]
        n = len(b)
        # Precompute prefix bitmask of occs in block `bi` -> O(1) mask per interval (i, j)!
        pref_mask = [0] * (n + 1)
        for k in range(n):
            oid = occ_idx.get((bi, k))
            pref_mask[k + 1] = pref_mask[k] | ((1 << oid) if oid is not None else 0)
        if pref_mask[n] == 0:
            continue
        for i in range(n):
            mj = mja[i]
            pm_i = pref_mask[i]
            if pref_mask[mj] == pm_i:
                continue
            rpi = redP[i]
            for j in range(i + 2, mj + 1):
                m = pref_mask[j] ^ pm_i
                if m == 0 or redP[j] != rpi:
                    continue
                sub = b[i:j]
                if sub in ctx.whole:
                    continue
                eout_masks[sub] |= m
    sol = solve_eout_set_cover_milp(len(occs), eout_masks, max_k=rem_k, time_limit=min(5.0, max(0.5, deadline - time.perf_counter())))
    if sol is not None:
        cand = s_in + sol
        if len(cand) <= budget and verify_dict_w2(ctx.programs, cand, ctx.rule):
            return cand
    return None


def forced_block_components(blocks: list[str], letters: list[str]) -> list[list[str]]:
    """Partition `letters` into connected components under forced-block co-occurrence."""
    parent = {c: c for c in letters}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for blk in blocks:
        if len(blk) >= 2:
            r0 = find(blk[0])
            for ch in blk[1:]:
                r1 = find(ch)
                if r0 != r1:
                    parent[r1] = r0
    groups: dict[str, list[str]] = defaultdict(list)
    for c in letters:
        groups[find(c)].append(c)
    return [sorted(g) for g in sorted(groups.values(), key=lambda g: g[0])]


def solve_peel_dag(
    programs: list[str],
    rule: str,
    budget: int,
    timeout_s: float = 240.0,
    max_nodes: int = 3000,
    max_branch_dirs: int = 24,
    max_peel_depth: int = 6,
    alpha_filter: set[str] | None = None,
) -> dict[str, Any]:
    t0 = time.perf_counter()
    deadline = t0 + timeout_s

    # Stage 0: Fast multi-field rank check
    all_blocks = forced_blocks_w2(programs)
    if alpha_filter is not None:
        blocks = [blk for blk in all_blocks if all(ch in alpha_filter for ch in blk)]
        letters = sorted(alpha_filter)
    else:
        blocks = all_blocks
        letters = sorted(set("".join(programs)))
    whole = set(programs)

    # Trivial alphabet primal check (only at top level)
    if alpha_filter is None and len(letters) <= budget and not any(c in whole for c in letters):
        if verify_dict_w2(programs, letters, rule):
            return {"answer": "yes", "evidence": "alphabet", "dictionary": letters, "solve_wall_s": round(time.perf_counter() - t0, 3)}

    best_field = None
    for p, b in ((1_000_000_007, 2), (998_244_353, 3), (3, 2)):
        r, ker = compute_rank_kernel(blocks, letters, p, b)
        if best_field is None or r > best_field[0]:
            best_field = (r, p, b, ker)
        if r > budget:
            return {
                "answer": "no",
                "evidence": "block_rank",
                "rank": r,
                "prime": p,
                "base": b,
                "certified_lower_bound": r,
                "certificate": {"schema": "bits-rank/v1", "rule": rule, "prime": p, "base": b, "rank": r, "refutes": r - 1},
                "solve_wall_s": round(time.perf_counter() - t0, 3),
            }

    # Stage 0.5: Disjoint-alphabet connected-component decomposition (`bits-split/v1`)
    if alpha_filter is None:
        comps = forced_block_components(blocks, letters)
        if len(comps) >= 2:
            comp_certs: list[dict[str, Any]] = []
            comp_lbs: list[int] = []
            total_nodes = 0
            # Start each component at its best multi-field rank
            for comp_letters in comps:
                cset = set(comp_letters)
                cblocks = [blk for blk in blocks if all(ch in cset for ch in blk)]
                best_r, best_p, best_b = 0, 1_000_000_007, 2
                for p, b in ((1_000_000_007, 2), (998_244_353, 3), (3, 2)):
                    r_c, _ = compute_rank_kernel(cblocks, comp_letters, p, b)
                    if r_c > best_r:
                        best_r, best_p, best_b = r_c, p, b
                cur_lb = best_r
                cur_cert: dict[str, Any] = {
                    "schema": "bits-rank/v1",
                    "rule": rule,
                    "prime": best_p,
                    "base": best_b,
                    "rank": best_r,
                    "refutes": max(0, best_r - 1),
                }
                cur_nodes = 1
                # Push lower bound upward while component still has slack below |comp_letters|
                while cur_lb < len(comp_letters) and time.perf_counter() < deadline - 2.0:
                    sub = solve_peel_dag(
                        programs,
                        rule,
                        cur_lb,
                        timeout_s=min(5.0, max(0.5, (deadline - time.perf_counter()) / len(comps))),
                        max_nodes=500,
                        alpha_filter=cset,
                    )
                    if sub.get("answer") == "no" and sub.get("certificate") is not None:
                        cur_lb = int(sub["certified_lower_bound"])
                        cur_cert = sub["certificate"]
                        cur_nodes = int(sub.get("nodes", 1))
                    else:
                        break
                comp_lbs.append(cur_lb)
                comp_certs.append({"letters": comp_letters, "certificate": cur_cert})
                total_nodes += cur_nodes
                if sum(comp_lbs) > budget:
                    break
            # Only keep components with lb >= 1 (skip trivial empty components)
            kept = [c for c, lb in zip(comp_certs, comp_lbs) if lb >= 1]
            kept_sum = sum(lb for lb in comp_lbs if lb >= 1)
            if kept_sum > budget and len(kept) >= 2:
                return {
                    "answer": "no",
                    "evidence": "component_split",
                    "rank": best_field[0],
                    "certified_lower_bound": kept_sum,
                    "nodes": total_nodes,
                    "certificate": {
                        "schema": "bits-split/v1",
                        "rule": rule,
                        "refutes": budget,
                        "lowerBound": kept_sum,
                        "components": kept,
                    },
                    "solve_wall_s": round(time.perf_counter() - t0, 3),
                }

    # Prefer large prime (10^9+7, 2) or (998244353, 3) for branching/peel (avoid small p=3 unless rank strictly higher)
    r_main, p_main, b_main, _ = best_field
    if p_main < 1000:
        p_main, b_main = 1_000_000_007, 2

    ctx = PeelDAGContext(programs, rule=rule, prime=p_main, base=b_main, alpha_filter=alpha_filter)
    spare_root = budget - ctx.rank
    if spare_root < 0:
        return {
            "answer": "no",
            "evidence": "block_rank",
            "rank": ctx.rank,
            "prime": p_main,
            "base": b_main,
            "certified_lower_bound": ctx.rank,
            "certificate": {"schema": "bits-rank/v1", "rule": rule, "prime": p_main, "base": b_main, "rank": ctx.rank, "refutes": ctx.rank - 1},
            "solve_wall_s": round(time.perf_counter() - t0, 3),
        }

    # Reserve 70% of timeout for Peel-DAG + Subspace-Guided Primal, 30% for fallback primal
    proof_deadline = t0 + timeout_s * 0.72
    found_dict: list[str] | None = None
    nodes: list[dict] = []
    outer_memo: dict[tuple, int | None] = {}
    peel_memo: dict[tuple, int | None] = {}

    def build_sec_ctx(sp: tuple):
        s_out = {c for c in ctx.letters if any(reduce_vec(ctx.phi_char[c], sp, ctx.prime))}
        s_in = sorted(c for c in ctx.letters if c not in s_out)
        b_in = [b for b in ctx.blocks if all(ch not in s_out for ch in b)]
        r_in, ker_in = compute_rank_kernel(b_in, s_in, ctx.prime, ctx.base)
        d_in = len(ker_in)
        col_in = {c: i for i, c in enumerate(s_in)}
        phi_in_char = {c: tuple(row[col_in[c]] % ctx.prime for row in ker_in) for c in s_in}
        redP_all = [[reduce_vec(pk, sp, ctx.prime) for pk in ctx.block_prefix[bi]] for bi in range(len(ctx.blocks))]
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

        def ein_covers_and_dirs(bi: int, pos: int, phi_in_sp: tuple):
            b = ctx.blocks[bi]
            c_vec = phi_in_char[b[pos]]
            if not any(reduce_vec(c_vec, phi_in_sp, ctx.prime)):
                return True, set()
            dirs = {canonical_extend(phi_in_sp, c_vec, ctx.prime)}
            n = len(b)
            seg_l = pos
            while seg_l > 0 and b[seg_l - 1] not in s_out:
                seg_l -= 1
            seg_r = pos + 1
            while seg_r < n and b[seg_r] not in s_out:
                seg_r += 1
            P_in = pin_prefix[bi]
            redP = [reduce_vec(P_in[k], phi_in_sp, ctx.prime) for k in range(n + 1)]
            mja = ctx.block_max_j[bi]
            pow_inv = pow(ctx.inv_b, seg_l, ctx.prime)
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
                        dirs.add(canonical_extend(phi_in_sp, diff, ctx.prime))
                pow_inv = (pow_inv * ctx.inv_b) % ctx.prime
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
            "get_eout_covers": get_eout_covers,
            "ein_covers_and_dirs": ein_covers_and_dirs,
            "cand_in_occs": cand_in_occs,
            "get_dual": get_dual,
        }

    def prove_peel(sp: tuple, sc: dict, phi_in_sp: tuple, f_out_extra: frozenset[tuple[int, int]], depth: int) -> int | None:
        if time.perf_counter() > proof_deadline or len(nodes) > max_nodes:
            return None
        key = (sp, phi_in_sp, f_out_extra)
        if key in peel_memo:
            return peel_memo[key]
        all_occs, lb_out, denom, nz = sc["get_dual"](f_out_extra)
        if sc["r_in"] + len(phi_in_sp) + lb_out > budget:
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

        if depth >= max_peel_depth:
            peel_memo[key] = None
            return None

        cands = []
        for bi, pos in sc["cand_in_occs"]:
            if time.perf_counter() > proof_deadline:
                return None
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
                elif depth <= 2 and len(in_dirs) <= 4:
                    cands.append((2, len(in_dirs), bi, pos, in_dirs, True))
        cands.sort(key=lambda x: (x[0], x[1]))

        seen_sig = set()
        tried = 0
        for prio, n_dirs, bi, pos, in_dirs, has_out in cands:
            if time.perf_counter() > proof_deadline or tried >= 12:
                break
            sig = (has_out, frozenset(in_dirs)) if not has_out else (bi, pos)
            if sig in seen_sig:
                continue
            seen_sig.add(sig)
            tried += 1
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

    def prove_outer(sp: tuple, spare: int) -> int | None:
        nonlocal found_dict
        if found_dict is not None or time.perf_counter() > proof_deadline or len(nodes) > max_nodes:
            return None
        key = (sp, spare)
        if key in outer_memo:
            return outer_memo[key]
        bc = ctx.best_dag_cut(sp, proof_deadline)
        if bc == "TIMEOUT":
            return None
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
            if len(dirs) > max_branch_dirs:
                outer_memo[key] = None
                return None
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
            # All blocks DAG-reachable in `sp`!
            # First test Subspace-Guided Primal (only at top level)
            if alpha_filter is None:
                cand_d = try_subspace_primal(ctx, sp, budget, min(proof_deadline, time.perf_counter() + 6.0))
                if cand_d is not None:
                    found_dict = cand_d
                    return None
            if spare > 0:
                outer_memo[key] = None
                return None
            # spare == 0 -> enter Peel + Fractional LP Dual!
            sc = build_sec_ctx(sp)
            pidx = prove_peel(sp, sc, (), frozenset(), depth=0)
            outer_memo[key] = pidx
            return pidx

    root_idx = None
    if spare_root <= 6:
        root_idx = prove_outer((), spare_root)

    if found_dict is not None:
        return {
            "answer": "yes",
            "evidence": "subspace_primal",
            "rank": ctx.rank,
            "dictionary": found_dict,
            "solve_wall_s": round(time.perf_counter() - t0, 3),
        }

    if root_idx is not None:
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
            "rule": rule,
            "prime": ctx.prime,
            "base": ctx.base,
            "letters": ctx.letters,
            "kernel": ctx.kernel,
            "refutes": budget,
            "lowerBound": budget + 1,
            "nodes": ordered,
        }
        return {
            "answer": "no",
            "evidence": "peel_dag",
            "rank": ctx.rank,
            "certified_lower_bound": budget + 1,
            "nodes": len(ordered),
            "certificate": cert,
            "solve_wall_s": round(time.perf_counter() - t0, 3),
        }

    if alpha_filter is not None:
        return {"answer": None, "evidence": None, "rank": ctx.rank, "solve_wall_s": round(time.perf_counter() - t0, 3)}

    # Stage 2: Subspace-Guided Primal BFS (for feasible budgets where proof search aborted early)
    if time.perf_counter() < deadline - 2.0:
        primal_deadline = min(deadline - 2.0, time.perf_counter() + min(15.0, (deadline - time.perf_counter()) * 0.4))
        frontier = {()}
        for _depth in range(min(spare_root + 1, 6)):
            if time.perf_counter() > primal_deadline or not frontier:
                break
            nxt: set[tuple] = set()
            for sp in sorted(frontier)[:32]:
                if time.perf_counter() > primal_deadline:
                    break
                bc = ctx.best_dag_cut(sp, primal_deadline)
                if bc == "TIMEOUT":
                    break
                if bc is None:
                    cand_d = try_subspace_primal(ctx, sp, budget, primal_deadline)
                    if cand_d is not None:
                        return {
                            "answer": "yes",
                            "evidence": "subspace_primal",
                            "rank": ctx.rank,
                            "dictionary": cand_d,
                            "solve_wall_s": round(time.perf_counter() - t0, 3),
                        }
                else:
                    dirs, _, _ = bc
                    if len(dirs) <= 24:
                        nxt.update(dirs)
            frontier = nxt

    # Stage 3: Fallback primal using v1/v2 ladder & hybrid constructors if time remains
    rem_s = deadline - time.perf_counter()
    if rem_s > 2.0 and (V2_HARNESS / "sixbit_arm.py").exists():
        try:
            sys.path.insert(0, str(V2_HARNESS))
            import sixbit_arm as SA  # noqa: E402
            j_lvl = max(0, budget - ctx.rank)
            res_lad = SA.run_ladder(programs, j_lvl, min(rem_s * 0.4, 20.0))
            d_cand = res_lad.get("dictionary") if isinstance(res_lad, dict) else None
            if d_cand is not None and len(d_cand) <= budget and verify_dict_w2(programs, d_cand, rule):
                return {
                    "answer": "yes",
                    "evidence": "ladder_primal",
                    "rank": ctx.rank,
                    "dictionary": d_cand,
                    "solve_wall_s": round(time.perf_counter() - t0, 3),
                }
            rem_s2 = deadline - time.perf_counter()
            if rem_s2 > 2.0:
                res_hyb = SA.run_hybrid(programs, budget, j_lvl, rem_s2 - 1.0)
                d_cand = res_hyb.get("dictionary") if isinstance(res_hyb, dict) else None
                if d_cand is not None and len(d_cand) <= budget and verify_dict_w2(programs, d_cand, rule):
                    return {
                        "answer": "yes",
                        "evidence": "hybrid_primal",
                        "rank": ctx.rank,
                        "dictionary": d_cand,
                        "solve_wall_s": round(time.perf_counter() - t0, 3),
                    }
        except Exception:
            pass

    return {
        "answer": "unknown",
        "evidence": "none",
        "rank": ctx.rank,
        "solve_wall_s": round(time.perf_counter() - t0, 3),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("question", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--timeout", type=float, default=240.0)
    args = ap.parse_args()

    q = json.loads(args.question.read_text(encoding="utf-8"))
    res = solve_peel_dag(q["programs"], q["rule"], int(q["budget"]), timeout_s=args.timeout)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    ans_out = {k: v for k, v in res.items() if k not in ("certificate", "dictionary")}
    ans_out.update({"arm": "sixbit-v3", "rule": q["rule"], "budget": int(q["budget"])})
    (args.out_dir / "answer.json").write_text(json.dumps(ans_out, indent=2), encoding="utf-8")
    if "certificate" in res:
        (args.out_dir / "certificate.json").write_text(json.dumps(res["certificate"]), encoding="utf-8")
    if "dictionary" in res:
        (args.out_dir / "dictionary.json").write_text(json.dumps(res["dictionary"]), encoding="utf-8")
    print(json.dumps(ans_out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
