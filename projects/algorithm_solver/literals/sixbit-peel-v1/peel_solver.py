#!/usr/bin/env python3
"""Six-Bit Peel solver (`bits-peel-certificate/v1`).

Combines three structural mechanisms for checkable minimum shared dictionary
impossibility proofs under both capped (`W2_cap160`) and uncapped (`W2_uncapped`)
W2 rules:
  1. O(m^2) prefix-run algebraic compression over suffix-array shared bounds
     (eliminating O(L^2) substring enumeration and fragment caps).
  2. Untrusted 2-ply lookahead branch ordering with distinct-branch deduplication
     and DAG memoization.
  3. Recursive subspace peeling (`peel_branch` / `peel_dual`): when a branch node
     reaches a zero-spare subspace Phi with no stuck primary positions, partition
     remaining dictionaries into D_in (characters in S_in, spelling blocks B_in
     without S_out via secondary kernel phi_in and secondary rank r_in) and D_out
     (entries touching S_out, lower-bounded by pairwise-unco-coverable
     occurrence packings I_out), recursively peeling secondary free positions.

The standalone clean-room verifier (`verify_peel.py`) checks every step without
importing or trusting this module.
"""
from __future__ import annotations

import json
import sys
import time
from typing import Any

FIELDS: tuple[tuple[int, int], ...] = ((1_000_000_007, 2), (998_244_353, 3))
CAP_160 = 160
HARD_CAP_NODES = 5_000
HARD_CAP_JSON_BYTES = 2_000_000

try:
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp
    from scipy.sparse import csc_matrix

    _HAS_SCIPY = True
except Exception:
    _HAS_SCIPY = False


def forced_blocks_w2(programs: list[str]) -> list[str]:
    """Split input files wherever an adjacent code-point pair appears in < 2 files."""
    owners: dict[str, set[int]] = {}
    for pi, p in enumerate(programs):
        for i in range(len(p) - 1):
            owners.setdefault(p[i : i + 2], set()).add(pi)
    blocks: set[str] = set()
    for p in programs:
        start = 0
        for i in range(len(p) - 1):
            if len(owners[p[i : i + 2]]) < 2:
                blocks.add(p[start : i + 1])
                start = i + 1
        blocks.add(p[start:])
    return sorted(blocks)


def reduced_rows(vectors: list[list[int]], prime: int) -> dict[int, list[int]]:
    """Return RREF pivot_col -> normalized row over F_prime."""
    basis: dict[int, list[int]] = {}
    for raw in vectors:
        v = list(raw)
        for piv, row in basis.items():
            vp = v[piv]
            if vp:
                v = [(a - vp * b) % prime for a, b in zip(v, row)]
        piv = next((j for j, x in enumerate(v) if x), None)
        if piv is None:
            continue
        inv = pow(v[piv], prime - 2, prime)
        v = [(x * inv) % prime for x in v]
        for other, row in list(basis.items()):
            ro = row[piv]
            if ro:
                basis[other] = [(a - ro * b) % prime for a, b in zip(row, v)]
        basis[piv] = v
    return basis


def canonical_extend(
    space: tuple[tuple[int, tuple[int, ...]], ...],
    vec: tuple[int, ...],
    prime: int,
) -> tuple[tuple[int, tuple[int, ...]], ...]:
    """Return canonical RREF basis of span(space U {vec}) over F_prime."""
    v = list(vec)
    for piv, row in space:
        vp = v[piv]
        if vp:
            v = [(a - vp * b) % prime for a, b in zip(v, row)]
    piv = next((j for j, x in enumerate(v) if x), None)
    if piv is None:
        return space
    inv = pow(v[piv], prime - 2, prime)
    vt = tuple((x * inv) % prime for x in v)
    out: list[tuple[int, tuple[int, ...]]] = []
    for other, row in space:
        ro = row[piv]
        if ro:
            row = tuple((a - ro * b) % prime for a, b in zip(row, vt))
        out.append((other, row))
    out.append((piv, vt))
    out.sort(key=lambda item: item[0])
    return tuple(out)


def reduce_vec(
    vec: tuple[int, ...],
    space: tuple[tuple[int, tuple[int, ...]], ...],
    prime: int,
) -> tuple[int, ...]:
    if not space:
        return vec
    v = list(vec)
    for piv, row in space:
        vp = v[piv]
        if vp:
            v = [(a - vp * b) % prime for a, b in zip(v, row)]
    return tuple(v)


def _compute_sa_lcp(arr: list[int]) -> tuple[list[int], list[int], list[int]]:
    """Compute O(N log N) Suffix Array, rank array, and Kasai LCP on an int sequence."""
    n = len(arr)
    if n == 0:
        return [], [], []
    # Coordinate-compress arr values so initial ranks lie in [0, n-1]
    uniq = sorted(set(arr))
    cmap = {val: idx for idx, val in enumerate(uniq)}
    rk = [cmap[val] for val in arr]
    sa = list(range(n))
    k = 1
    while k < n:
        sa.sort(key=lambda i: (rk[i], rk[i + k] if i + k < n else -1))
        tmp = [0] * n
        for idx in range(1, n):
            prev_i, cur_i = sa[idx - 1], sa[idx]
            prev_pair = (rk[prev_i], rk[prev_i + k] if prev_i + k < n else -1)
            cur_pair = (rk[cur_i], rk[cur_i + k] if cur_i + k < n else -1)
            tmp[cur_i] = tmp[prev_i] + (1 if cur_pair != prev_pair else 0)
        rk = tmp
        if rk[sa[-1]] == n - 1:
            break
        k <<= 1

    # Kasai LCP: lcp[r] = LCP(sa[r-1], sa[r]) for r >= 1
    rank_pos = [0] * n
    for pos, suf in enumerate(sa):
        rank_pos[suf] = pos
    lcp = [0] * n
    h = 0
    for i in range(n):
        pos = rank_pos[i]
        if pos == 0:
            h = 0
            continue
        j = sa[pos - 1]
        while i + h < n and j + h < n and arr[i + h] == arr[j + h]:
            h += 1
        lcp[pos] = h
        if h > 0:
            h -= 1
    return sa, rank_pos, lcp


def shared_max_lengths_w2(programs: list[str], byte_cap: int | None) -> list[list[int]]:
    """For each (prog_idx, i), return exact max character count L such that
    programs[prog_idx][i:i+L] occurs in >= 2 distinct files (and fits <= byte_cap
    UTF-8 bytes if byte_cap is set).
    """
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

    sa, rank_pos, lcp = _compute_sa_lcp(arr)

    left_diff = [0] * n
    for pos in range(1, n):
        if owner[sa[pos]] != owner[sa[pos - 1]]:
            left_diff[pos] = lcp[pos]
        else:
            prev_val = left_diff[pos - 1]
            cur_lcp = lcp[pos]
            left_diff[pos] = prev_val if prev_val < cur_lcp else cur_lcp

    right_diff = [0] * n
    for pos in range(n - 2, -1, -1):
        if owner[sa[pos]] != owner[sa[pos + 1]]:
            right_diff[pos] = lcp[pos + 1]
        else:
            next_val = right_diff[pos + 1]
            cur_lcp = lcp[pos + 1]
            right_diff[pos] = next_val if next_val < cur_lcp else cur_lcp

    out: list[list[int]] = []
    for pid, prog in enumerate(programs):
        base_off = offsets[pid]
        plen = len(prog)
        row = [0] * plen
        for i in range(plen):
            pos = rank_pos[base_off + i]
            shared_chars = left_diff[pos] if left_diff[pos] >= right_diff[pos] else right_diff[pos]
            if shared_chars > plen - i:
                shared_chars = plen - i
            if byte_cap is not None and shared_chars > 0:
                b_bytes = 0
                j = i
                lim = i + shared_chars
                while j < lim:
                    cb = len(prog[j].encode("utf-8"))
                    if b_bytes + cb > byte_cap:
                        break
                    b_bytes += cb
                    j += 1
                shared_chars = j - i
            row[i] = shared_chars
        out.append(row)
    return out


def compute_rank_kernel(
    blocks: list[str],
    letters: list[str],
    prime: int,
    base: int,
) -> tuple[int, list[list[int]]]:
    """Compute F_prime rank and canonical kernel basis rows for blocks over letters."""
    col = {c: i for i, c in enumerate(letters)}
    vecs: list[list[int]] = []
    for b in blocks:
        if not b:
            continue
        v = [0] * len(letters)
        w = 1
        for ch in b:
            v[col[ch]] = (v[col[ch]] + w) % prime
            w = (w * base) % prime
        vecs.append(v)
    rr = reduced_rows(vecs, prime)
    kernel: list[list[int]] = []
    for fc in range(len(letters)):
        if fc in rr:
            continue
        z = [0] * len(letters)
        z[fc] = 1
        for piv, row in rr.items():
            rv = row[fc]
            if rv:
                z[piv] = (prime - rv) % prime
        kernel.append(z)
    return len(rr), kernel


def _pair_has_nonwhole_legal(
    b: str,
    s1: int,
    e1: int,
    s2: int,
    e2: int,
    max_j_at: list[int],
    whole: set[str],
    min_i: int = 0,
    max_j: int | None = None,
) -> bool:
    """True iff some i in [max(s1, min_i), e1] and j in [s2, min(e2, max_j_at[i], max_j)]
    gives a valid substring b[i:j] of length >= 2 not equal to any whole input program.
    """
    i_lo = s1 if s1 >= min_i else min_i
    n = len(b)
    j_cap_global = n if max_j is None else max_j
    for i in range(i_lo, min(e1 + 1, n)):
        mj = max_j_at[i]
        if mj > j_cap_global:
            mj = j_cap_global
        j_lo = s2 if s2 >= i + 2 else i + 2
        if mj < j_lo:
            continue
        for j in range(j_lo, min(e2 + 1, mj + 1)):
            if b[i:j] not in whole:
                return True
    return False


def _solve_max_packing_occs(
    n_occs: int,
    masks: list[int],
    forced_indices: list[int],
) -> list[int]:
    """Return subset of `forced_indices` with zero pairwise mask conflicts, maximizing count."""
    if not forced_indices:
        return []
    filt = 0
    for oi in forced_indices:
        filt |= 1 << oi
    sub_masks_set: set[int] = set()
    for m in masks:
        sm = m & filt
        if sm.bit_count() >= 2:
            sub_masks_set.add(sm)
    # Remove dominated conflict sets (m1 subset of m2 -> constraint for m2 implies m1)
    by_size = sorted(sub_masks_set, key=lambda x: x.bit_count(), reverse=True)
    maximal: list[int] = []
    for m in by_size:
        if not any((m & M) == m for M in maximal):
            maximal.append(m)

    if not maximal:
        return list(forced_indices)

    if _HAS_SCIPY:
        o2r = {oi: r for r, oi in enumerate(forced_indices)}
        ri: list[int] = []
        ci: list[int] = []
        vv: list[float] = []
        for c_idx, m in enumerate(maximal):
            mm = m
            while mm:
                lsb = mm & -mm
                oi = lsb.bit_length() - 1
                ri.append(o2r[oi])
                ci.append(c_idx)
                vv.append(1.0)
                mm ^= lsb
        A_pack = csc_matrix((vv, (ci, ri)), shape=(len(maximal), len(forced_indices)))
        res = milp(
            c=-np.ones(len(forced_indices)),
            integrality=np.ones(len(forced_indices)),
            bounds=Bounds(0, 1),
            constraints=LinearConstraint(A_pack, -np.inf, 1.0),
        )
        if res.success and res.x is not None:
            return [forced_indices[r] for r, val in enumerate(res.x) if val > 0.5]

    # Greedy fallback if SciPy unavailable or fails: min-degree independent set
    conflict = {oi: 0 for oi in forced_indices}
    for m in maximal:
        mm = m
        while mm:
            lsb = mm & -mm
            oi = lsb.bit_length() - 1
            conflict[oi] |= m & ~(1 << oi)
            mm ^= lsb
    remaining = set(forced_indices)
    chosen: list[int] = []
    while remaining:
        best_oi = min(remaining, key=lambda x: (conflict[x] & ~0).bit_count())
        chosen.append(best_oi)
        rem_drop = conflict[best_oi] | (1 << best_oi)
        remaining = {x for x in remaining if not ((rem_drop >> x) & 1)}
    return chosen


def solve_peel(
    programs: list[str],
    *,
    rule: str = "W2_cap160",
    start_level: int = 0,
    max_level: int = 8,
    max_depth: int = 8,
    peel_max_depth: int = 5,
    time_budget_s: float = 55.0,
    q_cap: int = 48,
    lookahead_k: int = 10,
    max_branch_try: int = 6,
) -> dict[str, Any]:
    """Search for checkable impossibility certificates up to r + max_level.

    Returns result dict containing `certified_lower_bound`, `certificate` (or None),
    timing breakdown, node/byte counts, and leaf types used.
    """
    if rule not in ("W2_cap160", "W2_uncapped"):
        raise ValueError(f"Unsupported rule: {rule}")
    byte_cap = CAP_160 if rule == "W2_cap160" else None

    t0 = time.perf_counter()
    deadline = t0 + time_budget_s

    letters = sorted(set("".join(programs)))
    alpha = len(letters)
    whole = set(programs)
    blocks = forced_blocks_w2(programs)

    best: tuple[int, int, int, list[list[int]]] | None = None
    for prime, base in FIELDS:
        rank, ker = compute_rank_kernel(blocks, letters, prime, base)
        if best is None or rank > best[2]:
            best = (prime, base, rank, ker)
    assert best is not None
    prime, base, r, kernel = best
    d = alpha - r

    result: dict[str, Any] = {
        "rule": rule,
        "rank": r,
        "alphabet": alpha,
        "nullity": d,
        "certified_lower_bound": r,
        "certificate": None,
        "certificate_nodes": 0,
        "certificate_bytes": 0,
        "leaf_kinds_used": [],
        "stopped_reason": None,
        "elapsed_seconds": 0.0,
    }

    if d == 0:
        result["stopped_reason"] = "saturated"
        result["elapsed_seconds"] = round(time.perf_counter() - t0, 6)
        return result

    col = {c: i for i, c in enumerate(letters)}
    phi_char = {c: tuple(z[col[c]] for z in kernel) for c in letters}
    zero = (0,) * d
    free_all = {c for c in letters if phi_char[c] != zero}

    wit = shared_max_lengths_w2(programs, byte_cap=byte_cap)
    free_blocks = [b for b in blocks if any(c in free_all for c in b)]

    # Build O(m^2) prefix-run data per free block
    block_runs: list[tuple[str, list[int], list[tuple[int, int, tuple[int, ...]]], list[list[tuple[int, tuple[int, ...]]]], list[int]]] = []
    # Map block string -> list of (prog_idx, offset_in_prog) for max_j_at lookup
    for b in free_blocks:
        n = len(b)
        prog_idx, p_off = next((pi, pr.find(b)) for pi, pr in enumerate(programs) if b in pr)
        wrow = wit[prog_idx]
        max_j_at = [min(n, i + wrow[p_off + i]) for i in range(n)]

        P: list[tuple[int, ...]] = []
        cur = [0] * d
        P.append(tuple(cur))
        w = 1
        free_pos: list[int] = []
        for k, ch in enumerate(b):
            pc = phi_char[ch]
            if pc != zero:
                free_pos.append(k)
                for idx in range(d):
                    pv = pc[idx]
                    if pv:
                        cur[idx] = (cur[idx] + w * pv) % prime
            w = (w * base) % prime
            P.append(tuple(cur))

        runs: list[tuple[int, int, tuple[int, ...]]] = []
        k = 0
        while k <= n:
            val = P[k]
            s = k
            while k <= n and P[k] == val:
                k += 1
            runs.append((s, k - 1, val))

        mj_per_run = [
            max((max_j_at[i] for i in range(rs, min(re + 1, n))), default=0)
            for rs, re, _ in runs
        ]
        adj_runs: list[list[tuple[int, tuple[int, ...]]]] = [[] for _ in range(len(runs))]
        for r1 in range(len(runs)):
            s1, e1, v1 = runs[r1]
            mj1 = mj_per_run[r1]
            for r2 in range(r1 + 1, len(runs)):
                s2, e2, v2 = runs[r2]
                if mj1 < s2:
                    break
                if _pair_has_nonwhole_legal(b, s1, e1, s2, e2, max_j_at, whole):
                    diff = tuple((v2[idx] - v1[idx]) % prime for idx in range(d))
                    adj_runs[r1].append((r2, diff))
        block_runs.append((b, free_pos, runs, adj_runs, max_j_at))

    # Map ALL blocks (including non-free) to max_j_at for peeling use
    all_max_j_at: dict[str, list[int]] = {}
    for b, _, _, _, mja in block_runs:
        all_max_j_at[b] = mja

    def stuck_analysis(
        space: tuple[tuple[int, tuple[int, ...]], ...],
    ) -> list[tuple[int, int, int, str, set[tuple[tuple[int, tuple[int, ...]], ...]]]]:
        stuck: list[tuple[int, int, int, str, set[tuple[tuple[int, tuple[int, ...]], ...]]]] = []
        for bi, (b, free_pos, runs, adj_runs, _) in enumerate(block_runs):
            redP = [reduce_vec(r_item[2], space, prime) for r_item in runs]
            for t, pos in enumerate(free_pos):
                ch = b[pos]
                if not any(reduce_vec(phi_char[ch], space, prime)):
                    continue
                has_zero = False
                cdirs = {canonical_extend(space, phi_char[ch], prime)}
                for r1 in range(0, t + 1):
                    rp1 = redP[r1]
                    for r2, diff in adj_runs[r1]:
                        if r2 < t + 1:
                            continue
                        if rp1 == redP[r2]:
                            has_zero = True
                            break
                        cdirs.add(canonical_extend(space, diff, prime))
                    if has_zero:
                        break
                if not has_zero:
                    stuck.append((len(cdirs), bi, pos, ch, cdirs))
        stuck.sort(key=lambda item: item[0])
        return stuck

    def attempt_peeling(
        space: tuple[tuple[int, tuple[int, ...]], ...],
        budget_t: int,
        add_node_fn: Any,
        raw_nodes: list[dict[str, Any]],
    ) -> int | None:
        """At a non-stuck spare==0 outer node, try secondary rank + packing peeling."""
        if time.perf_counter() >= deadline:
            return None
        space_rows = [list(row) for _, row in space]
        singles_out = {c for c in letters if any(reduce_vec(phi_char[c], space, prime))}
        if not singles_out:
            return None
        singles_in = sorted(c for c in letters if c not in singles_out)
        b_in = [b for b in blocks if not any(c in singles_out for c in b)]
        r_in, ker_in = compute_rank_kernel(b_in, singles_in, prime, base)
        d_in = len(singles_in) - r_in
        if r_in + (0 if not singles_out else 1) > budget_t:
            pass  # Check full bound cleanly below
        scol = {c: i for i, c in enumerate(singles_in)}
        phi_in_char = {c: tuple(z[scol[c]] for z in ker_in) for c in singles_in}
        zero_in = (0,) * d_in
        free_in_chars = {c for c in singles_in if phi_in_char[c] != zero_in}

        # Collect occurrences of (singles_out U free_in_chars) in blocks containing singles_out or free_in_chars
        all_occs: list[tuple[str, int, str, bool]] = []
        omap: dict[tuple[int, int], int] = {}
        rel_blocks: list[tuple[int, str, list[int]]] = []
        for bi, b in enumerate(blocks):
            if not any((c in singles_out or c in free_in_chars) for c in b):
                continue
            mja = all_max_j_at.get(b)
            if mja is None:
                pidx, poff = next((pi, pr.find(b)) for pi, pr in enumerate(programs) if b in pr)
                wrow = wit[pidx]
                mja = [min(len(b), i + wrow[poff + i]) for i in range(len(b))]
                all_max_j_at[b] = mja
            rel_blocks.append((bi, b, mja))
            for pos, ch in enumerate(b):
                if ch in singles_out or ch in free_in_chars:
                    omap[(bi, pos)] = len(all_occs)
                    all_occs.append((b, pos, ch, ch in singles_out))

        out_only_idxs = [oi for oi, item in enumerate(all_occs) if item[3]]
        if not out_only_idxs:
            return None

        # 1. Exact E_out(space) cover masks over all_occs using outer prefix-run equality!
        eout_tok_masks: dict[str, int] = {}
        for bi, b, mja in rel_blocks:
            if not any(c in singles_out for c in b):
                continue
            n = len(b)
            P = [None] * (n + 1)
            cur = [0] * d
            P[0] = (0,) * d
            w = 1
            for k, ch in enumerate(b):
                pc = phi_char[ch]
                if pc != zero:
                    for idx in range(d):
                        pv = pc[idx]
                        if pv:
                            cur[idx] = (cur[idx] + w * pv) % prime
                w = (w * base) % prime
                P[k + 1] = tuple(cur)
            by_redP: dict[tuple[int, ...], list[int]] = {}
            for k, pk in enumerate(P):
                rk = reduce_vec(pk, space, prime)
                by_redP.setdefault(rk, []).append(k)
            pref_sing_out = [0] * (n + 1)
            pref_occ = [0] * (n + 1)
            for k in range(n):
                pref_sing_out[k + 1] = pref_sing_out[k] + (1 if b[k] in singles_out else 0)
                oi = omap.get((bi, k))
                pref_occ[k + 1] = pref_occ[k] | (1 << oi if oi is not None else 0)
            for rk, idxs in by_redP.items():
                if len(idxs) < 2:
                    continue
                for ai in range(len(idxs)):
                    i = idxs[ai]
                    if i >= n:
                        continue
                    mj = mja[i]
                    for bi_ in range(ai + 1, len(idxs)):
                        j = idxs[bi_]
                        if j > mj:
                            break
                        if j - i < 2:
                            continue
                        if pref_sing_out[j] == pref_sing_out[i]:
                            continue
                        occ_m = pref_occ[j] ^ pref_occ[i]
                        if not occ_m:
                            continue
                        s = b[i:j]
                        if s in whole:
                            continue
                        eout_tok_masks[s] = eout_tok_masks.get(s, 0) | occ_m

        eout_masks = list(set(eout_tok_masks.values()))
        eout_can = [any((m >> oi) & 1 for m in eout_masks) for oi in range(len(all_occs))]

        # 2. Exact E_in(space) secondary prefix-runs per maximal S_in-only stretch containing free_in_chars!
        # Wait: every legal E_in(space) entry touching a free_in position lies strictly inside a contiguous
        # S_in-only interval [L_in, R_in), and its phi(e) is automatically in space!
        # Map each free_in occ index oi -> (ein_adj_info or precomputed per-segment!)
        in_segments: list[tuple[int, str, int, int, list[int], list[tuple[int, int, tuple[int, ...]]], list[list[tuple[int, tuple[int, ...]]]]]] = []
        free_in_to_seg: dict[int, tuple[int, int]] = {}  # oi -> (seg_idx, t_idx_in_seg)

        for bi, b, mja in rel_blocks:
            n = len(b)
            pos = 0
            while pos < n:
                if b[pos] in singles_out:
                    pos += 1
                    continue
                seg_l = pos
                while pos < n and b[pos] not in singles_out:
                    pos += 1
                seg_r = pos
                if seg_r - seg_l < 1:
                    continue
                if not any(b[k] in free_in_chars for k in range(seg_l, seg_r)):
                    continue
                # Compute phi_in prefix vectors on [seg_l .. seg_r] in O((seg_r - seg_l))!
                cur_in = [0] * d_in
                P_in: list[tuple[int, ...]] = [tuple(cur_in)]
                w = 1
                seg_free_ois: list[int] = []
                for k in range(seg_l, seg_r):
                    ch = b[k]
                    pc = phi_in_char[ch]
                    if pc != zero_in:
                        seg_free_ois.append(omap[(bi, k)])
                        for idx in range(d_in):
                            pv = pc[idx]
                            if pv:
                                cur_in[idx] = (cur_in[idx] + w * pv) % prime
                    w = (w * base) % prime
                    P_in.append(tuple(cur_in))
                runs_in: list[tuple[int, int, tuple[int, ...]]] = []
                rk_idx = 0
                slen = seg_r - seg_l
                while rk_idx <= slen:
                    val = P_in[rk_idx]
                    rs = rk_idx
                    while rk_idx <= slen and P_in[rk_idx] == val:
                        rk_idx += 1
                    runs_in.append((rs, rk_idx - 1, val))
                mj_run = [
                    max((mja[seg_l + ii] - seg_l for ii in range(rs, min(re + 1, slen))), default=0)
                    for rs, re, _ in runs_in
                ]
                adj_in: list[list[tuple[int, tuple[int, ...]]]] = [[] for _ in range(len(runs_in))]
                for r1 in range(len(runs_in)):
                    s1, e1, v1 = runs_in[r1]
                    mj1 = min(slen, mj_run[r1])
                    for r2 in range(r1 + 1, len(runs_in)):
                        s2, e2, v2 = runs_in[r2]
                        if mj1 < s2:
                            break
                        # Check non-whole legal substring completely inside b[seg_l : seg_r]
                        ok = False
                        for ii in range(s1, min(e1 + 1, slen)):
                            lim_j = min(slen, mja[seg_l + ii] - seg_l, e2)
                            j_lo = max(s2, ii + 2)
                            if lim_j < j_lo:
                                continue
                            for jj in range(j_lo, lim_j + 1):
                                if b[seg_l + ii : seg_l + jj] not in whole:
                                    ok = True
                                    break
                            if ok:
                                break
                        if ok:
                            diff = tuple((v2[idx] - v1[idx]) % prime for idx in range(d_in))
                            adj_in[r1].append((r2, diff))
                seg_idx = len(in_segments)
                for t_idx, oi in enumerate(seg_free_ois):
                    free_in_to_seg[oi] = (seg_idx, t_idx)
                in_segments.append((bi, b, seg_l, seg_r, seg_free_ois, runs_in, adj_in))

        pack_cache: dict[tuple[int, ...], list[int]] = {}

        def get_pack(extra_fout: tuple[int, ...]) -> list[int]:
            if extra_fout not in pack_cache:
                forced = out_only_idxs + list(extra_fout)
                pack_cache[extra_fout] = _solve_max_packing_occs(len(all_occs), eout_masks, forced)
            return pack_cache[extra_fout]

        peel_memo: dict[tuple[tuple[tuple[int, tuple[int, ...]], ...], tuple[int, ...]], int | None] = {}

        def peel_prove(
            phi_in: tuple[tuple[int, tuple[int, ...]], ...],
            extra_fout: tuple[int, ...],
            pdepth: int,
        ) -> int | None:
            if time.perf_counter() >= deadline:
                return None
            pkey = (phi_in, extra_fout)
            if pkey in peel_memo:
                return peel_memo[pkey]

            chosen_pack = get_pack(extra_fout)
            lb = r_in + len(phi_in) + len(chosen_pack)
            if lb > budget_t:
                nidx = add_node_fn(
                    {
                        "kind": "peel_dual",
                        "space": space_rows,
                        "spare": 0,
                        "phi_in": [list(row) for _, row in phi_in],
                        "r_in": r_in,
                        "secondary_letters": singles_in,
                        "secondary_kernel": ker_in,
                        "packing_occs": [[all_occs[oi][0], all_occs[oi][1]] for oi in sorted(chosen_pack)],
                    }
                )
                peel_memo[pkey] = nidx
                return nidx

            if pdepth >= peel_max_depth or len(phi_in) >= d_in:
                peel_memo[pkey] = None
                return None

            # Find stuck free_in occurrences across in_segments!
            best_by_char: dict[str, tuple[int, int, set[tuple[tuple[int, tuple[int, ...]], ...]], bool]] = {}
            extra_set = set(extra_fout)
            p_out = len(chosen_pack)

            for seg_idx, (bi, b, seg_l, seg_r, seg_free_ois, runs_in, adj_in) in enumerate(in_segments):
                red_in = [reduce_vec(r_item[2], phi_in, prime) for r_item in runs_in]
                for t_idx, oi in enumerate(seg_free_ois):
                    if oi in extra_set:
                        continue
                    ch = all_occs[oi][2]
                    if not any(reduce_vec(phi_in_char[ch], phi_in, prime)):
                        continue
                    has0 = False
                    in_dirs = {canonical_extend(phi_in, phi_in_char[ch], prime)}
                    for r1 in range(0, t_idx + 1):
                        rp1 = red_in[r1]
                        for r2, diff in adj_in[r1]:
                            if r2 < t_idx + 1:
                                continue
                            if rp1 == red_in[r2]:
                                has0 = True
                                break
                            in_dirs.add(canonical_extend(phi_in, diff, prime))
                        if has0:
                            break
                    if has0:
                        continue
                    can_o = eout_can[oi]
                    if can_o:
                        new_fout = tuple(sorted(extra_fout + (oi,)))
                        if len(get_pack(new_fout)) <= p_out and pdepth + 1 >= peel_max_depth:
                            continue
                    bcnt = len(in_dirs) + (1 if can_o else 0)
                    prev = best_by_char.get(ch)
                    if prev is None or bcnt < prev[0]:
                        best_by_char[ch] = (bcnt, oi, in_dirs, can_o)

            if not best_by_char:
                peel_memo[pkey] = None
                return None

            for bcnt, oi, in_dirs, can_o in sorted(best_by_char.values(), key=lambda x: x[0])[:6]:
                b_str, b_pos, _, _ = all_occs[oi]
                in_child_idxs: list[int] = []
                ok = True
                for nsp in sorted(in_dirs):
                    cidx = peel_prove(nsp, extra_fout, pdepth + 1)
                    if cidx is None:
                        ok = False
                        break
                    in_child_idxs.append(cidx)
                out_child_idx: int | None = None
                if ok and can_o:
                    new_fout = tuple(sorted(extra_fout + (oi,)))
                    out_child_idx = peel_prove(phi_in, new_fout, pdepth + 1)
                    if out_child_idx is None:
                        ok = False
                if ok:
                    nidx = add_node_fn(
                        {
                            "kind": "peel_branch",
                            "space": space_rows,
                            "spare": 0,
                            "phi_in": [list(row) for _, row in phi_in],
                            "block": b_str,
                            "position": b_pos,
                            "in_children": in_child_idxs,
                            "out_child": out_child_idx,
                        }
                    )
                    peel_memo[pkey] = nidx
                    return nidx

            peel_memo[pkey] = None
            return None

        return peel_prove((), (), 0)

    # Outer iterative-deepening over j = start_level .. min(max_level, d)
    eff_start = max(0, start_level)
    eff_max = min(max_level, d)
    for j in range(eff_start, eff_max + 1):
        if time.perf_counter() >= deadline:
            result["stopped_reason"] = f"level {j}: time limit"
            break
        budget_t = r + j
        raw_nodes: list[dict[str, Any]] = []
        memo: dict[tuple[tuple[tuple[int, tuple[int, ...]], ...], int], int | None] = {}
        aborted = [None]

        def add_node(nd: dict[str, Any]) -> int | None:
            if len(raw_nodes) >= HARD_CAP_NODES:
                aborted[0] = "node_cap_exceeded"
                return None
            idx = len(raw_nodes)
            raw_nodes.append(nd)
            return idx

        def prove_node(
            space: tuple[tuple[int, tuple[int, ...]], ...],
            spare: int,
            depth: int,
        ) -> int | None:
            if aborted[0] is not None:
                return None
            if time.perf_counter() >= deadline:
                aborted[0] = "time_limit"
                return None
            key = (space, spare)
            if key in memo:
                return memo[key]

            space_rows = [list(row) for _, row in space]
            st = stuck_analysis(space)

            if spare == 0:
                if st:
                    _, bi, pos, _, _ = st[0]
                    idx = add_node(
                        {
                            "kind": "stuck",
                            "space": space_rows,
                            "spare": 0,
                            "block": free_blocks[bi],
                            "position": pos,
                        }
                    )
                    memo[key] = idx
                    return idx
                pidx = attempt_peeling(space, budget_t, add_node, raw_nodes)
                memo[key] = pidx
                return pidx

            if not st or depth >= max_depth:
                memo[key] = None
                return None

            # Deduplicate candidates by frozenset(child_dirs), then rank top lookahead_k by 2-ply heuristic!
            unique_cands: list[tuple[int, int, int, tuple[tuple[tuple[int, tuple[int, ...]], ...], ...]]] = []
            seen_sets: set[frozenset[tuple[tuple[int, tuple[int, ...]], ...]]] = set()
            for q, bi, pos, _ch, cdirs in st:
                if q > q_cap:
                    break
                fs = frozenset(cdirs)
                if fs in seen_sets:
                    continue
                seen_sets.add(fs)
                unique_cands.append((q, bi, pos, tuple(sorted(cdirs))))
                if len(unique_cands) >= max(lookahead_k * 2, 16):
                    break

            if not unique_cands:
                memo[key] = None
                return None

            # Untrusted 2-ply lookahead ordering when spare >= 2
            scored: list[tuple[tuple[int, int, int], int, int, tuple[tuple[tuple[int, tuple[int, ...]], ...], ...]]] = []
            if spare >= 2 and len(unique_cands) > 1 and unique_cands[0][0] > 1:
                for q, bi, pos, ctuple in unique_cands[:lookahead_k]:
                    if time.perf_counter() >= deadline:
                        break
                    child_qs: list[int] = []
                    nonstuck = 0
                    for csp in ctuple:
                        cst = stuck_analysis(csp)
                        if not cst:
                            nonstuck += 1
                            child_qs.append(9999)
                        else:
                            child_qs.append(cst[0][0])
                    score = (nonstuck, sum(child_qs), q)
                    scored.append((score, bi, pos, ctuple))
                scored.sort(key=lambda item: item[0])
            else:
                for q, bi, pos, ctuple in unique_cands[:max_branch_try]:
                    scored.append(((0, 0, q), bi, pos, ctuple))

            for _, bi, pos, ctuple in scored[:max_branch_try]:
                child_idxs: list[int] = []
                ok = True
                for csp in ctuple:
                    cidx = prove_node(csp, spare - 1, depth + 1)
                    if cidx is None:
                        ok = False
                        break
                    child_idxs.append(cidx)
                if ok:
                    idx = add_node(
                        {
                            "kind": "branch",
                            "space": space_rows,
                            "spare": spare,
                            "block": free_blocks[bi],
                            "position": pos,
                            "children": child_idxs,
                        }
                    )
                    memo[key] = idx
                    return idx

            memo[key] = None
            return None

        root_idx = prove_node((), j, 0)
        if root_idx is None:
            result["stopped_reason"] = f"level {j}: {aborted[0] or 'undecided'}"
            break

        # Compact reachable subgraph so node 0 is always root
        remap: dict[int, int] = {}
        compacted: list[dict[str, Any]] = []

        def compact_dfs(old_i: int) -> int:
            if old_i in remap:
                return remap[old_i]
            new_i = len(compacted)
            remap[old_i] = new_i
            nd = dict(raw_nodes[old_i])
            compacted.append(nd)
            kind = nd["kind"]
            if kind == "branch":
                nd["children"] = [compact_dfs(c) for c in nd["children"]]
            elif kind == "peel_branch":
                nd["in_children"] = [compact_dfs(c) for c in nd["in_children"]]
                if nd.get("out_child") is not None:
                    nd["out_child"] = compact_dfs(nd["out_child"])
            return new_i

        compact_dfs(root_idx)

        cert = {
            "schema": "bits-peel-certificate/v1",
            "rule": rule,
            "prime": prime,
            "base": base,
            "letters": letters,
            "kernel": kernel,
            "refutes": budget_t,
            "lowerBound": budget_t + 1,
            "nodes": compacted,
        }
        raw_bytes = len(json.dumps(cert, separators=(",", ":")).encode("utf-8"))
        if len(compacted) > HARD_CAP_NODES or raw_bytes > HARD_CAP_JSON_BYTES:
            result["stopped_reason"] = f"level {j}: certificate exceeded hard caps ({len(compacted)} nodes, {raw_bytes} bytes)"
            break

        result["certified_lower_bound"] = budget_t + 1
        result["certificate"] = cert
        result["certificate_nodes"] = len(compacted)
        result["certificate_bytes"] = raw_bytes
        result["leaf_kinds_used"] = sorted({nd["kind"] for nd in compacted if nd["kind"] not in ("branch", "peel_branch")})
    else:
        result["stopped_reason"] = f"completed up to max_level={eff_max}"

    result["elapsed_seconds"] = round(time.perf_counter() - t0, 6)
    return result


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: peel_solver.py <programs.json> <out_cert.json> [--rule W2_cap160|W2_uncapped] [--time 55] [--start-level 0] [--max-level 8]", file=sys.stderr)
        return 2
    in_path, out_path = sys.argv[1], sys.argv[2]
    rule = "W2_cap160"
    time_s = 55.0
    start_level = 0
    max_level = 8
    args = sys.argv[3:]
    i = 0
    while i < len(args):
        if args[i] == "--rule":
            rule = args[i + 1]
            i += 2
        elif args[i] == "--time":
            time_s = float(args[i + 1])
            i += 2
        elif args[i] == "--start-level":
            start_level = int(args[i + 1])
            i += 2
        elif args[i] == "--max-level":
            max_level = int(args[i + 1])
            i += 2
        else:
            raise SystemExit(f"Unknown arg: {args[i]}")
    with open(in_path, encoding="utf-8") as f:
        payload = json.load(f)
    programs = payload["programs"] if isinstance(payload, dict) else payload
    res = solve_peel(programs, rule=rule, start_level=start_level, max_level=max_level, time_budget_s=time_s)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(res, f, separators=(",", ":"))
    print(json.dumps({k: v for k, v in res.items() if k != "certificate"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
