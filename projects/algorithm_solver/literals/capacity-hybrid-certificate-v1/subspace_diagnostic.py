#!/usr/bin/env python3
"""Cheap 1-ply and 2-ply distinct-next-defect-subspace diagnostic for Rung 2 gating.

Given a corpus (or already-computed shared preprocessing: alphabet, forced blocks,
prime-field rank/kernel, and eligible fragments under W2 with 160-byte cap), computes
at the hardest uncovered free occurrences:
  - exact count of distinct next defect subspaces (projective directions in F_p^d / Phi),
    NOT raw fragment matches;
  - 2-ply lookahead over the distinct ply-1 subspaces of the hardest stuck occurrence
    (when ply-1 fan-out is bounded by `ply1_probe_cap`): how many children remain stuck,
    the per-child minimum distinct next 2-D defect subspaces, and the total / max 2-ply
    branch count;
  - exact diagnostic wall-clock time (`diagnostic_seconds`) so callers charge it honestly.

Pure Python + numpy; zero solver calls.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

FIELDS: tuple[tuple[int, int], ...] = ((1_000_000_007, 2), (998_244_353, 3))
CAP = 160


def forced_blocks_w2(programs: list[str]) -> list[str]:
    owners: dict[str, set[int]] = {}
    for n, p in enumerate(programs):
        for i in range(len(p) - 1):
            owners.setdefault(p[i : i + 2], set()).add(n)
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
    basis: dict[int, list[int]] = {}
    for raw in vectors:
        v = list(raw)
        for pivot, row in basis.items():
            if v[pivot]:
                f = v[pivot]
                v = [(a - f * b) % prime for a, b in zip(v, row)]
        pivot = next((j for j, x in enumerate(v) if x), None)
        if pivot is None:
            continue
        inv = pow(v[pivot], prime - 2, prime)
        v = [x * inv % prime for x in v]
        for other, row in list(basis.items()):
            if row[pivot]:
                f = row[pivot]
                basis[other] = [(a - f * b) % prime for a, b in zip(row, v)]
        basis[pivot] = v
    return basis


def canonical_extend(space: tuple[tuple[int, tuple[int, ...]], ...], vec: tuple[int, ...], prime: int) -> tuple[tuple[int, tuple[int, ...]], ...]:
    v = list(vec)
    for pivot, row in space:
        if v[pivot]:
            k = v[pivot]
            v = [(a - k * b) % prime for a, b in zip(v, row)]
    pivot = next((j for j, x in enumerate(v) if x), None)
    if pivot is None:
        return space
    inv = pow(v[pivot], prime - 2, prime)
    vt = tuple(x * inv % prime for x in v)
    out: list[tuple[int, tuple[int, ...]]] = []
    for other, row in space:
        if row[pivot]:
            k = row[pivot]
            row = tuple((a - k * b) % prime for a, b in zip(row, vt))
        out.append((other, row))
    out.append((pivot, vt))
    out.sort(key=lambda item: item[0])
    return tuple(out)


def suffix_shared_lengths_w2(programs: list[str], cap: int = CAP) -> list[list[int]]:
    """Exact maximum character length L (with <= cap characters, further bounded by UTF-8 bytes
    during enumeration) starting at each (pidx, i) that appears in >= 2 distinct programs."""
    items: list[tuple[str, int, int]] = []
    for pidx, s in enumerate(programs):
        n = len(s)
        for i in range(n):
            items.append((s[i : i + cap], pidx, i))
    items.sort(key=lambda item: item[0])
    wit = [[0] * len(s) for s in programs]
    if not items:
        return wit

    def lcp_len(a: str, b: str) -> int:
        lim = min(len(a), len(b))
        j = 0
        while j < lim and a[j] == b[j]:
            j += 1
        return j

    prev_diff = prev_suf = None
    prev_pid: int | None = None
    for suf, pidx, i in items:
        if prev_pid is not None and prev_pid != pidx:
            prev_diff = prev_suf
        if prev_diff is not None:
            v = lcp_len(suf, prev_diff)
            if v > wit[pidx][i]:
                wit[pidx][i] = v
        prev_suf, prev_pid = suf, pidx

    next_diff = next_suf = None
    next_pid: int | None = None
    for suf, pidx, i in reversed(items):
        if next_pid is not None and next_pid != pidx:
            next_diff = next_suf
        if next_diff is not None:
            v = lcp_len(suf, next_diff)
            if v > wit[pidx][i]:
                wit[pidx][i] = v
        next_suf, next_pid = suf, pidx

    return wit


def build_shared_defect_context(
    programs: list[str],
    *,
    fragment_limit: int = 600_000,
) -> dict[str, Any]:
    """Build exact forced blocks, best prime-field rank/kernel, free occurrences, and eligible
    fragments touching free characters (identical algebraic basis to capacity-ladder-v1)."""
    t0 = time.perf_counter()
    letters = sorted(set("".join(programs)))
    column = {c: n for n, c in enumerate(letters)}
    blocks = forced_blocks_w2(programs)
    whole = set(programs)

    def block_vectors(prime: int, base: int) -> list[list[int]]:
        out = []
        for b in blocks:
            v = [0] * len(letters)
            weight = 1
            for c in b:
                v[column[c]] = (v[column[c]] + weight) % prime
                weight = weight * base % prime
            out.append(v)
        return out

    best = None
    for prime, base in FIELDS:
        rows = reduced_rows(block_vectors(prime, base), prime)
        if best is None or len(rows) > len(best[2]):
            best = (prime, base, rows)
    assert best is not None
    prime, base, rows = best
    rank = len(rows)
    d = len(letters) - rank

    ctx: dict[str, Any] = {
        "programs": programs,
        "letters": letters,
        "alphabet": len(letters),
        "column": column,
        "blocks": blocks,
        "whole": whole,
        "prime": prime,
        "base": base,
        "rank": rank,
        "nullity": d,
        "saturated": d == 0,
        "fragment_limit_hit": False,
        "setup_seconds": round(time.perf_counter() - t0, 6),
    }
    if d == 0:
        return ctx

    kernel: list[list[int]] = []
    for free_col in (j for j in range(len(letters)) if j not in rows):
        z = [0] * len(letters)
        z[free_col] = 1
        for pivot, row in rows.items():
            z[pivot] = (-row[free_col]) % prime
        kernel.append(z)

    phi_char = {c: tuple(z[column[c]] for z in kernel) for c in letters}
    zero = (0,) * d
    free_all = {c for c in letters if phi_char[c] != zero}

    # Exact eligible multi-character fragments touching at least one free character (<= CAP UTF-8 bytes, >= 2 docs)
    # via O(N log N) bounded suffix array (exact equivalence to pairwise search).
    wit = suffix_shared_lengths_w2(programs, cap=CAP)
    fragments: dict[str, tuple[int, ...]] = {}
    for n, p in enumerate(programs):
        wrow = wit[n]
        starts: set[int] = set()
        for q, c in enumerate(p):
            if c in free_all:
                starts.update(range(max(0, q - CAP + 1), q + 1))
        for i in sorted(starts):
            wmax = wrow[i]
            if wmax < 2:
                continue
            sums = [0] * d
            weight = 1
            touched = False
            b_bytes = 0
            lim = min(len(p), i + wmax)
            for j in range(i, lim):
                ch = p[j]
                b_bytes += len(ch.encode("utf-8"))
                if b_bytes > CAP:
                    break
                pc = phi_char[ch]
                if pc != zero:
                    touched = True
                    for x in range(d):
                        if pc[x]:
                            sums[x] = (sums[x] + weight * pc[x]) % prime
                weight = weight * base % prime
                if j == i:
                    continue
                if not touched:
                    continue
                s = p[i : j + 1]
                if s not in whole and s not in fragments:
                    fragments[s] = tuple(sums)
                    if len(fragments) > fragment_limit:
                        ctx["fragment_limit_hit"] = True
                        ctx["setup_seconds"] = round(time.perf_counter() - t0, 6)
                        return ctx

    names = sorted(fragments)
    values = sorted(set(fragments.values()) | set(phi_char.values()))
    value_index = {f: idx for idx, f in enumerate(values)}
    value_matrix = np.array(values, dtype=np.int64).reshape(len(values), d)
    members: list[list[str]] = [[] for _ in values]
    for t in names:
        members[value_index[fragments[t]]].append(t)
    touches = {t: frozenset(c for c in t if c in free_all) for t in names}

    free_blocks = [b for b in blocks if any(c in free_all for c in b)]
    occurrence: dict[tuple[int, int], int] = {}
    occurrence_char: list[str] = []
    occurrence_at: list[tuple[int, int]] = []
    for bi, b in enumerate(free_blocks):
        for pos, c in enumerate(b):
            if c in free_all:
                occurrence[(bi, pos)] = len(occurrence_char)
                occurrence_char.append(c)
                occurrence_at.append((bi, pos))

    # Build place, cover, and through_occ in O(sum(|b| * w_block)) instead of O(|names| * sum(|b|))
    by_first_lens: dict[str, int] = {}
    for t in names:
        ch0 = t[0]
        tl = len(t)
        if tl > by_first_lens.get(ch0, 0):
            by_first_lens[ch0] = tl

    place: dict[str, list[tuple[int, int]]] = {t: [] for t in names}
    cover: dict[str, int] = {t: 0 for t in names}
    through_occ: list[list[str]] = [[] for _ in range(len(occurrence_char))]
    for bi, b in enumerate(free_blocks):
        blen = len(b)
        # Precompute prefix free-occurrence masks for O(1) span-cover lookup!
        occ_at_pos = [occurrence.get((bi, pos)) for pos in range(blen)]
        pref_mask = [0] * (blen + 1)
        for pos in range(blen):
            m = pref_mask[pos]
            o = occ_at_pos[pos]
            if o is not None:
                m |= 1 << o
            pref_mask[pos + 1] = m
        for i in range(blen):
            max_l = by_first_lens.get(b[i], 0)
            if max_l < 2:
                continue
            hi = min(blen, i + max_l)
            # Quick check: does [i, hi) contain ANY free occurrence?
            if pref_mask[hi] == pref_mask[i]:
                continue
            for j in range(i + 2, hi + 1):
                span_mask = pref_mask[j] ^ pref_mask[i]
                if not span_mask:
                    continue
                sub = b[i:j]
                if sub in fragments:
                    place[sub].append((bi, i))
                    cover[sub] |= span_mask
                    m = span_mask
                    while m:
                        low = m & -m
                        through_occ[low.bit_length() - 1].append(sub)
                        m ^= low

    char_mask = {c: 0 for c in free_all}
    for o, c in enumerate(occurrence_char):
        char_mask[c] |= 1 << o

    ctx.update(
        {
            "kernel": kernel,
            "phi_char": phi_char,
            "zero": zero,
            "free_all": free_all,
            "fragments": fragments,
            "names": names,
            "values": values,
            "value_index": value_index,
            "value_matrix": value_matrix,
            "members": members,
            "touches": touches,
            "free_blocks": free_blocks,
            "occurrence": occurrence,
            "occurrence_char": occurrence_char,
            "occurrence_at": occurrence_at,
            "place": place,
            "cover": cover,
            "through_occ": through_occ,
            "char_mask": char_mask,
            "setup_seconds": round(time.perf_counter() - t0, 6),
        }
    )
    return ctx


def _space_stuck_mask(ctx: dict[str, Any], space: tuple[tuple[int, tuple[int, ...]], ...]) -> int:
    prime = ctx["prime"]
    residual = ctx["value_matrix"].copy()
    for pivot, row in space:
        residual = (residual - residual[:, pivot : pivot + 1] * np.array(row, dtype=np.int64)) % prime
    inside_value = ~residual.any(axis=1)
    value_index = ctx["value_index"]
    phi_char = ctx["phi_char"]
    single_set = {c for c in ctx["letters"] if inside_value[value_index[phi_char[c]]]}
    free = ctx["free_all"] - single_set
    if not free:
        return 0
    need = 0
    char_mask = ctx["char_mask"]
    for c in free:
        need |= char_mask[c]
    covered = 0
    members = ctx["members"]
    touches = ctx["touches"]
    cover = ctx["cover"]
    for idx in np.nonzero(inside_value)[0]:
        for t in members[idx]:
            if not touches[t].isdisjoint(free):
                covered |= cover[t]
    return need & ~covered


def _best_stuck_occurrence(
    ctx: dict[str, Any],
    space: tuple[tuple[int, tuple[int, ...]], ...],
    stuck_mask: int,
    *,
    max_occurrences_checked: int = 24,
    max_per_char: int = 3,
) -> dict[str, Any] | None:
    """Inspect up to `max_occurrences_checked` stuck occurrences and pick the one minimizing
    distinct next defect subspaces `|{ space + <phi(e)> : e covers o }|` (NOT raw fragments)."""
    if stuck_mask == 0:
        return None
    prime = ctx["prime"]
    whole = ctx["whole"]
    phi_char = ctx["phi_char"]
    fragments = ctx["fragments"]
    occ_char = ctx["occurrence_char"]
    through_occ = ctx["through_occ"]
    char_mask = ctx["char_mask"]

    rem = stuck_mask
    per_char: dict[str, int] = {}
    checked = 0
    best: dict[str, Any] | None = None

    while rem and checked < max_occurrences_checked:
        o = (rem & -rem).bit_length() - 1
        rem &= ~(1 << o)
        c = occ_char[o]
        per_char[c] = per_char.get(c, 0) + 1
        if per_char[c] > max_per_char:
            rem &= ~char_mask[c]
            continue
        checked += 1
        frags = through_occ[o]
        raw_matches = len(frags) + (0 if c in whole else 1)
        phis = {fragments[t] for t in frags}
        if c not in whole:
            phis.add(phi_char[c])
        next_spaces: set[tuple[tuple[int, tuple[int, ...]], ...]] = set()
        for f in phis:
            bigger = canonical_extend(space, f, prime)
            if bigger != space:
                next_spaces.add(bigger)
        q = len(next_spaces)
        cand = {
            "occ": o,
            "char": c,
            "distinct_subspaces": q,
            "raw_matches": raw_matches,
            "spaces": sorted(next_spaces),
        }
        if best is None or (cand["distinct_subspaces"], cand["raw_matches"]) < (
            best["distinct_subspaces"],
            best["raw_matches"],
        ):
            best = cand
            if q <= 1:
                break
    return best


def run_two_ply_probe(
    programs_or_ctx: list[str] | dict[str, Any],
    *,
    baseline_certified_lb: int | None = None,
    baseline_certified_ub: int | None = None,
    ply1_probe_cap: int = 24,
    max_occurrences_checked: int = 24,
) -> dict[str, Any]:
    """Compute the cheap 1-ply and 2-ply distinct-next-defect-subspace diagnostic.

    When passed a prebuilt shared context dict, ONLY the probe itself is timed in
    `diagnostic_seconds` (shared preprocessing `setup_seconds` is also recorded).
    When passed `programs: list[str]`, both preprocessing and probe are timed.
    """
    t_total0 = time.perf_counter()
    if isinstance(programs_or_ctx, dict):
        ctx = programs_or_ctx
        setup_s = float(ctx.get("setup_seconds", 0.0))
    else:
        ctx = build_shared_defect_context(programs_or_ctx)
        setup_s = float(ctx.get("setup_seconds", 0.0))

    t_probe0 = time.perf_counter()
    r = int(ctx["rank"])
    alpha = int(ctx["alphabet"])
    d = int(ctx["nullity"])
    base_lb = r if baseline_certified_lb is None else max(r, int(baseline_certified_lb))
    base_ub = alpha if baseline_certified_ub is None else int(baseline_certified_ub)
    needed_levels_above_rank = max(0, base_lb - r)

    out: dict[str, Any] = {
        "alphabet": alpha,
        "rank": r,
        "nullity": d,
        "saturated": bool(ctx["saturated"]),
        "baseline_certified_lb": base_lb,
        "baseline_certified_ub": base_ub,
        "needed_levels_above_rank": needed_levels_above_rank,
        "fragment_limit_hit": bool(ctx["fragment_limit_hit"]),
        "free_fragments": 0 if ctx["saturated"] or ctx["fragment_limit_hit"] else len(ctx["names"]),
        "free_occurrences": 0 if ctx["saturated"] or ctx["fragment_limit_hit"] else len(ctx["occurrence_char"]),
        "ply1_stuck_occurrences": 0,
        "ply1_min_distinct_subspaces": None,
        "ply1_raw_matches_at_min": None,
        "ply2_probed": False,
        "ply2_children_probed": 0,
        "ply2_stuck_children": 0,
        "ply2_unstuck_children": 0,
        "ply2_all_stuck": False,
        "ply2_min_q2": None,
        "ply2_max_q2": None,
        "ply2_sum_q2": None,
        "ply2_sum_raw_matches": None,
        "setup_seconds": round(setup_s, 6),
        "probe_seconds": 0.0,
        "diagnostic_seconds": 0.0,
    }

    if ctx["saturated"] or ctx["fragment_limit_hit"]:
        t_now = time.perf_counter()
        out["probe_seconds"] = round(t_now - t_probe0, 6)
        out["diagnostic_seconds"] = round(t_now - t_total0, 6)
        return out

    root_stuck = _space_stuck_mask(ctx, ())
    out["ply1_stuck_occurrences"] = root_stuck.bit_count()
    best1 = _best_stuck_occurrence(
        ctx,
        (),
        root_stuck,
        max_occurrences_checked=max_occurrences_checked,
    )
    if best1 is not None:
        q1 = best1["distinct_subspaces"]
        out["ply1_min_distinct_subspaces"] = q1
        out["ply1_raw_matches_at_min"] = best1["raw_matches"]

        # 2-ply lookahead over distinct ply-1 defect subspaces when ply-1 fan-out is bounded
        if 0 < q1 <= ply1_probe_cap:
            out["ply2_probed"] = True
            q2_list: list[int] = []
            raw2_sum = 0
            stuck_children = 0
            unstuck_children = 0
            for child_space in best1["spaces"]:
                c_stuck = _space_stuck_mask(ctx, child_space)
                if c_stuck == 0:
                    unstuck_children += 1
                else:
                    stuck_children += 1
                    best2 = _best_stuck_occurrence(
                        ctx,
                        child_space,
                        c_stuck,
                        max_occurrences_checked=max_occurrences_checked,
                    )
                    assert best2 is not None
                    q2_list.append(best2["distinct_subspaces"])
                    raw2_sum += best2["raw_matches"]
            out["ply2_children_probed"] = q1
            out["ply2_stuck_children"] = stuck_children
            out["ply2_unstuck_children"] = unstuck_children
            out["ply2_all_stuck"] = (unstuck_children == 0 and stuck_children == q1)
            if q2_list:
                out["ply2_min_q2"] = min(q2_list)
                out["ply2_max_q2"] = max(q2_list)
                out["ply2_sum_q2"] = sum(q2_list)
                out["ply2_sum_raw_matches"] = raw2_sum

    t_now = time.perf_counter()
    out["probe_seconds"] = round(t_now - t_probe0, 6)
    out["diagnostic_seconds"] = round(t_now - t_total0, 6)
    return out


if __name__ == "__main__":
    # Quick dev-only CLI on the 59 seen corpora of capacity-ladder-v1
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here.parent / "capacity-ladder-v1"))
    import real_corpora  # noqa: E402

    sets = real_corpora.corpora()
    results = {}
    for name, progs in sets.items():
        results[name] = run_two_ply_probe(progs)
    print(json.dumps(results, indent=2))
