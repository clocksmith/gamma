#!/usr/bin/env python3
"""Untrusted witness compiler translating Gamma Six-Bit certificates into `.sbw`
witness files for the formally verified Lean 4 checker (`sixbit-lean-check`).

TRUST MODEL:
  This script is 100% UNTRUSTED. Its output is verified end-to-end against raw
  `QUESTION.json` by the compiled Lean 4 binary `sixbit-lean-check`, whose
  soundness (`SixBitLean.verifyCert_sound`) is proved in pure Lean 4 core with
  zero `sorry` and axioms `[propext, Classical.choice, Quot.sound]`.

Supported inputs:
  - `bits-peel-certificate/v1` (Peel trees: stuck, branch, peel_branch, peel_dual)
  - `bits-dag-peel/v1` (DAG-cut + Peel trees with general `reach` cuts)
  - `bits-defect-tree/v1` (legacy hybrid/ladder defect trees)
  - `block_rank` / rank-only certificates (pure linear-algebra lower bound)

Usage:
  python3 compile_witness.py <question.json> <cert.json|RANK> <out.sbw>
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path
from typing import Any


# ---------------------------------------------------------------------------
# Basic finite-field linear algebra over F_p
# ---------------------------------------------------------------------------

def rref_with_duals(vectors: list[list[int]], width: int, p: int) -> tuple[list[int], list[list[int]], dict[int, list[int]]]:
    """Select linearly independent rows (indices) and lower-triangular duals.

    Returns `(chosen_indices, duals, rref_basis)` such that for `v_i = vectors[chosen_indices[i]]`:
      - `duals[i] · v_i ≠ 0 (mod p)`
      - `duals[i] · v_j = 0 (mod p)` for all `j < i`.
    """
    basis: dict[int, list[int]] = {}
    chosen: list[int] = []
    duals: list[list[int]] = []
    for idx, raw in enumerate(vectors):
        v = [x % p for x in raw]
        for piv, row in basis.items():
            vp = v[piv]
            if vp:
                v = [(a - vp * b) % p for a, b in zip(v, row)]
        piv = next((j for j, x in enumerate(v) if x), None)
        if piv is None:
            continue
        # Construct dual vector h orthogonal to all previous RREF rows and h · v = v[piv] ≠ 0
        h = [0] * width
        h[piv] = 1
        for opiv, orow in basis.items():
            if orow[piv]:
                h[opiv] = (p - orow[piv]) % p
        chosen.append(idx)
        duals.append(h)
        # Insert normalized v into RREF basis
        inv = pow(v[piv], p - 2, p)
        v = [(x * inv) % p for x in v]
        for opiv, orow in list(basis.items()):
            ro = orow[piv]
            if ro:
                basis[opiv] = [(a - ro * b) % p for a, b in zip(orow, v)]
        basis[piv] = v
    return chosen, duals, basis


def kernel_from_rref(rref_basis: dict[int, list[int]], width: int, p: int) -> list[list[int]]:
    """Canonical nullspace basis rows orthogonal to `rref_basis`."""
    ker: list[list[int]] = []
    for fc in range(width):
        if fc in rref_basis:
            continue
        z = [0] * width
        z[fc] = 1
        for piv, row in rref_basis.items():
            if row[fc]:
                z[piv] = (p - row[fc]) % p
        ker.append(z)
    return ker


def dual_for_extension(basis_rows: list[list[int]], new_vec: list[int], width: int, p: int) -> list[int]:
    """Build dual `a` such that `a · b = 0` for `b in basis_rows` and `a · new_vec ≠ 0 (mod p)`."""
    _, _, rr = rref_with_duals(basis_rows, width, p)
    v = [x % p for x in new_vec]
    for piv, row in rr.items():
        vp = v[piv]
        if vp:
            v = [(a - vp * b) % p for a, b in zip(v, row)]
    piv = next((j for j, x in enumerate(v) if x), None)
    if piv is None:
        raise ValueError("new_vec lies in span(basis_rows); cannot construct non-orthogonal dual")
    a = [0] * width
    a[piv] = 1
    for opiv, orow in rr.items():
        if orow[piv]:
            a[opiv] = (p - orow[piv]) % p
    return a


def solve_span_step(basis_rows: list[list[int]], diff: list[int], target: list[int], width: int, p: int) -> tuple[int, list[int]]:
    """Solve `lam * diff + Σ_t coords[t] * basis_rows[t] ≡ target (mod p)` with `lam ≠ 0`."""
    s = len(basis_rows)
    # Build matrix M of shape (width, s + 1) with columns basis_rows[0..s-1], diff, and RHS target
    cols = basis_rows + [diff]
    mat = [[cols[c][r] % p for c in range(s + 1)] + [target[r] % p] for r in range(width)]
    piv_row = 0
    piv_cols: list[int] = []
    for c in range(s + 1):
        found = None
        for r in range(piv_row, width):
            if mat[r][c] % p != 0:
                found = r
                break
        if found is None:
            raise ValueError(f"Column {c} linearly dependent in solve_span_step")
        mat[piv_row], mat[found] = mat[found], mat[piv_row]
        inv = pow(mat[piv_row][c], p - 2, p)
        mat[piv_row] = [(x * inv) % p for x in mat[piv_row]]
        for r in range(width):
            if r != piv_row and mat[r][c] != 0:
                fac = mat[r][c]
                mat[r] = [(a - fac * b) % p for a, b in zip(mat[r], mat[piv_row])]
        piv_cols.append(c)
        piv_row += 1
    # Verify remaining rows have 0 RHS
    for r in range(piv_row, width):
        if mat[r][s + 1] % p != 0:
            raise ValueError("target not in span(basis_rows ∪ {diff})")
    sol = [mat[i][s + 1] % p for i in range(s + 1)]
    coords = sol[:s]
    lam = sol[s]
    if lam % p == 0:
        raise ValueError("solve_span_step yielded lam = 0 (target already in basis_rows)")
    return lam, coords


def canonical_space(rows: list[list[int]], width: int, p: int) -> tuple[tuple[int, tuple[int, ...]], ...]:
    _, _, rr = rref_with_duals(rows, width, p)
    return tuple((piv, tuple(row)) for piv, row in sorted(rr.items()))


def reduce_vec(vec: list[int] | tuple[int, ...], space: tuple[tuple[int, tuple[int, ...]], ...], p: int) -> tuple[int, ...]:
    v = [x % p for x in vec]
    for piv, row in space:
        vp = v[piv]
        if vp:
            v = [(a - vp * b) % p for a, b in zip(v, row)]
    return tuple(v)


def extend_space(space: tuple[tuple[int, tuple[int, ...]], ...], vec: list[int] | tuple[int, ...], p: int) -> tuple[tuple[int, tuple[int, ...]], ...]:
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


def find_avoiding_annihilator(basis_rows: list[list[int]], diffs: list[list[int]], width: int, p: int) -> list[int]:
    """Find a vector `a` orthogonal to `basis_rows` such that `a · d ≠ 0 (mod p)` for all `d in diffs`."""
    _, _, rr = rref_with_duals(basis_rows, width, p)
    f_perp = kernel_from_rref(rr, width, p)
    if not f_perp:
        raise ValueError("F^perp is empty; cannot find avoiding annihilator")
    # Try single basis vectors first
    for a in f_perp:
        if all(sum(x * y for x, y in zip(a, d)) % p != 0 for d in diffs):
            return a
    # Deterministic PRNG combinations over F_p
    rng = random.Random(20261213)
    for _ in range(500):
        coeffs = [rng.randrange(1, p) for _ in f_perp]
        a = [sum(c * row[j] for c, row in zip(coeffs, f_perp)) % p for j in range(width)]
        if all(sum(x * y for x, y in zip(a, d)) % p != 0 for d in diffs):
            return a
    raise ValueError("Failed to find single avoiding annihilator in F^perp")


# ---------------------------------------------------------------------------
# Corpus forced blocks and uncapped exact maxShared via Suffix Array + LCP
# ---------------------------------------------------------------------------

def forced_block_locs(programs: list[str]) -> tuple[list[tuple[int, int, int, str]], dict[str, tuple[int, int, int]]]:
    """Return all forced block occurrences `(pidx, start, stop, text)` and canonical `block_str -> loc`."""
    pairs: dict[str, set[int]] = {}
    for pi, text in enumerate(programs):
        for i in range(len(text) - 1):
            pairs.setdefault(text[i : i + 2], set()).add(pi)
    all_locs: list[tuple[int, int, int, str]] = []
    by_str: dict[str, tuple[int, int, int]] = {}
    for pi, text in enumerate(programs):
        start = 0
        for i in range(len(text) - 1):
            if len(pairs[text[i : i + 2]]) < 2:
                stop = i + 1
                blk = text[start:stop]
                all_locs.append((pi, start, stop, blk))
                by_str.setdefault(blk, (pi, start, stop))
                start = stop
        blk = text[start:]
        all_locs.append((pi, start, len(text), blk))
        by_str.setdefault(blk, (pi, start, len(text)))
    return all_locs, by_str


def uncapped_shared_max_lengths(programs: list[str]) -> list[list[int]]:
    """Exact uncapped max shared substring length at every `(pidx, pos)` across >= 2 distinct files."""
    seq: list[int] = []
    owners: list[int] = []
    offs: list[int] = []
    for pid, s in enumerate(programs):
        offs.append(len(seq))
        for ch in s:
            seq.append(ord(ch))
            owners.append(pid)
        seq.append(-1 - pid)
        owners.append(pid)
    n = len(seq)
    uniq = sorted(set(seq))
    cmap = {val: i for i, val in enumerate(uniq)}
    rk = [cmap[v] for v in seq]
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

    # Kasai LCP
    lcp = [0] * n
    h = 0
    for i in range(n):
        r = rk[i]
        if r > 0:
            j = sa[r - 1]
            while i + h < n and j + h < n and seq[i + h] == seq[j + h] and seq[i + h] >= 0:
                h += 1
            lcp[r] = h
            if h > 0:
                h -= 1

    # Nearest different-owner suffix left and right in SA order
    best = [0] * n
    cur_min = 0
    prev_own = -1
    for r in range(n):
        idx = sa[r]
        own = owners[idx]
        if seq[idx] < 0:
            prev_own = -1
            cur_min = 0
            continue
        if prev_own == -1:
            cur_min = 0
        elif own != prev_own:
            cur_min = lcp[r]
        else:
            cur_min = min(cur_min, lcp[r])
        if cur_min > best[idx]:
            best[idx] = cur_min
        prev_own = own

    cur_min = 0
    next_own = -1
    for r in range(n - 1, -1, -1):
        idx = sa[r]
        own = owners[idx]
        if seq[idx] < 0:
            next_own = -1
            cur_min = 0
            continue
        if next_own == -1:
            cur_min = 0
        elif own != next_own:
            cur_min = lcp[r + 1]
        else:
            cur_min = min(cur_min, lcp[r + 1])
        if cur_min > best[idx]:
            best[idx] = cur_min
        next_own = own

    out: list[list[int]] = []
    for pid, s in enumerate(programs):
        o = offs[pid]
        L = len(s)
        out.append([min(L - i, best[o + i]) for i in range(L)])
    return out


def word_vec(word: str, col: dict[str, int], m: int, p: int, b: int) -> list[int]:
    v = [0] * m
    w = 1
    for ch in word:
        c = col.get(ch)
        if c is not None:
            v[c] = (v[c] + w) % p
        w = (w * b) % p
    return v


def prefix_phi(blk: str, phi_char: dict[str, list[int]], d: int, p: int, b: int) -> list[list[int]]:
    P: list[list[int]] = [[0] * d]
    cur = [0] * d
    w = 1
    for ch in blk:
        pc = phi_char.get(ch)
        if pc is not None:
            for j in range(d):
                if pc[j]:
                    cur[j] = (cur[j] + w * pc[j]) % p
        w = (w * b) % p
        P.append(list(cur))
    return P


def eligible_crossing_pairs(
    programs_set: set[str],
    byte_cap: int | None,
    blk: str,
    reach: list[bool],
    max_shared: list[int],
) -> list[tuple[int, int]]:
    """Exact mirror of `VerifyCore.eligibleCrossingPairs`."""
    n = len(blk)
    out: list[tuple[int, int]] = []
    for i in range(n):
        if not reach[i]:
            continue
        mj = min(n, i + max_shared[i])
        # single char (i, i+1)
        if not reach[i + 1]:
            w1 = blk[i : i + 1]
            if w1 not in programs_set:
                out.append((i, i + 1))
        # multi-char (i, j) with j >= i+2
        for j in range(i + 2, mj + 1):
            if reach[j]:
                continue
            w = blk[i:j]
            if w in programs_set:
                continue
            if byte_cap is not None and len(w.encode("utf-8")) > byte_cap:
                continue
            out.append((i, j))
    return out


# ---------------------------------------------------------------------------
# Witness Serialization (.sbw)
# ---------------------------------------------------------------------------

class SBWWriter:
    def __init__(self, magic: str = "SBW1") -> None:
        self.tokens: list[str] = [magic]

    def nat(self, n: int) -> None:
        assert n >= 0, f"negative nat: {n}"
        self.tokens.append(str(n))

    def bool_list(self, bs: list[bool]) -> None:
        self.nat(len(bs))
        for x in bs:
            self.nat(1 if x else 0)

    def nat_list(self, xs: list[int]) -> None:
        self.nat(len(xs))
        for x in xs:
            self.nat(x)

    def matrix(self, rows: list[list[int]]) -> None:
        self.nat(len(rows))
        for r in rows:
            self.nat_list(r)

    def block_loc(self, loc: tuple[int, int, int]) -> None:
        self.nat(loc[0])
        self.nat(loc[1])
        self.nat(loc[2])

    def block_loc_list(self, locs: list[tuple[int, int, int]]) -> None:
        self.nat(len(locs))
        for loc in locs:
            self.block_loc(loc)

    def cover_map_list(self, cms: list[tuple[int, int, int, int, list[int]]]) -> None:
        self.nat(len(cms))
        for i, j, cidx, lam, coords in cms:
            self.nat(i)
            self.nat(j)
            self.nat(cidx)
            self.nat(lam)
            self.nat_list(coords)

    def write(self, path: Path) -> None:
        path.write_text(" ".join(self.tokens) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Main compiler for all certificate schemas
# ---------------------------------------------------------------------------

def compile_witness(
    q: dict[str, Any],
    cert: dict[str, Any] | None,
    alpha_filter: set[str] | None = None,
    writer: SBWWriter | None = None,
) -> SBWWriter:
    programs: list[str] = q["programs"]
    rule: str = q["rule"]
    budget: int = q["budget"]
    byte_cap = 160 if rule == "W2_cap160" else None
    whole = set(programs)

    # Disjoint-alphabet split certificate (`SBW2`)
    if cert is not None and cert.get("schema") == "bits-split/v1":
        w = SBWWriter(magic="SBW2")
        w.nat(int(cert["refutes"]))
        comps = cert["components"]
        w.nat(len(comps))
        for comp in comps:
            af_letters = sorted(comp["letters"])
            w.nat_list([ord(c) for c in af_letters])
            sub_q = {"programs": programs, "rule": rule, "budget": int(comp["certificate"]["refutes"])}
            compile_witness(sub_q, comp["certificate"], alpha_filter=set(af_letters), writer=w)
        return w

    all_locs, block_to_loc = forced_block_locs(programs)
    if alpha_filter is not None:
        letters = sorted(alpha_filter)
        filtered_keys = [blk for blk in sorted(block_to_loc.keys()) if all(ch in alpha_filter for ch in blk)]
    else:
        letters = sorted(set("".join(programs)))
        filtered_keys = sorted(block_to_loc.keys())
    col = {c: i for i, c in enumerate(letters)}
    alpha_cps = [ord(c) for c in letters]

    # Case 1: Pure rank certificate (no cert JSON, or block_rank schema)
    if cert is None or cert.get("schema") in (None, "bits-rank/v1") and "nodes" not in (cert or {}):
        cand_fields = [(1_000_000_007, 2), (998_244_353, 3), (3, 2)]
        if cert and "prime" in cert and "base" in cert:
            cand_fields.insert(0, (cert["prime"], cert["base"]))
        best = None
        for p, b in cand_fields:
            uniq_locs = [block_to_loc[blk] for blk in filtered_keys]
            bvecs = [word_vec(programs[pi][st:sp], col, len(letters), p, b) for pi, st, sp in uniq_locs]
            chosen, duals, rr = rref_with_duals(bvecs, len(letters), p)
            if best is None or len(chosen) > best[0]:
                best = (len(chosen), p, b, [uniq_locs[i] for i in chosen], duals, rr)
        assert best is not None
        rank, p, b, rank_blocks, rank_duals, rr = best
        if rank <= budget:
            raise ValueError(f"Pure rank {rank} does not exceed budget {budget}")
        ker = kernel_from_rref(rr, len(letters), p)
        w = writer if writer is not None else SBWWriter()
        w.nat(p)
        w.nat(b)
        w.nat(rank - 1)  # refutes
        w.nat_list(alpha_cps)
        w.block_loc_list(rank_blocks)
        w.matrix(rank_duals)
        w.matrix(ker)
        w.nat(0)  # ProofNode.rankLeaf
        return w

    schema = cert.get("schema", "")
    p = int(cert["prime"])
    b = int(cert["base"])

    # Recompute rank blocks, duals, and check kernel matches cert["kernel"]
    uniq_blocks = filtered_keys
    uniq_locs = [block_to_loc[blk] for blk in uniq_blocks]
    bvecs = [word_vec(blk, col, len(letters), p, b) for blk in uniq_blocks]
    chosen, duals, rr = rref_with_duals(bvecs, len(letters), p)
    rank_blocks = [uniq_locs[i] for i in chosen]
    rank = len(rank_blocks)

    if "kernel" in cert:
        ker = [[x % p for x in row] for row in cert["kernel"]]
    else:
        ker = kernel_from_rref(rr, len(letters), p)
    d = len(ker)
    phi_char = {c: [ker[t][col[c]] % p for t in range(d)] for c in letters}

    # Uncapped shared max lengths per program
    uncapped_ms = uncapped_shared_max_lengths(programs)

    def block_max_shared(loc: tuple[int, int, int]) -> list[int]:
        pi, st, sp = loc
        n = sp - st
        row = uncapped_ms[pi]
        return [min(n - i, row[st + i]) for i in range(n)]

    # Support bits-peel-certificate/v1 and bits-dag-peel/v1 (indexed nodes list)
    if schema in ("bits-peel-certificate/v1", "bits-dag-peel/v1"):
        nodes = cert["nodes"]
        refutes = int(cert["refutes"])

        w = writer if writer is not None else SBWWriter()
        w.nat(p)
        w.nat(b)
        w.nat(refutes)
        w.nat_list(alpha_cps)
        w.block_loc_list(rank_blocks)
        w.matrix(duals)
        w.matrix(ker)

        # Helper: emit PeelNode recursively given secondary context
        def emit_peel_node(
            idx: int,
            basis_in: list[list[int]],
            s_out_set: set[str],
            alpha_in_letters: list[str],
            ker_in: list[list[int]],
            phi_in_char: dict[str, list[int]],
            d_in: int,
        ) -> None:
            nd = nodes[idx]
            kind = nd["kind"]
            if kind == "peel_dual":
                w.nat(0)  # PeelNode.dualLeaf
                pack_raw = nd["packing_occs"]
                w.nat(len(pack_raw))
                for b_str, pos in pack_raw:
                    loc = block_to_loc[b_str]
                    w.block_loc(loc)
                    w.nat(pos)
                    w.nat_list(block_max_shared(loc))
            elif kind == "peel_frac_dual":
                w.nat(2)  # PeelNode.fracDualLeaf
                w.nat(int(nd["denom"]))
                w_raw = nd["weighted_occs"]
                w.nat(len(w_raw))
                for b_str, pos, wt in w_raw:
                    loc = block_to_loc[b_str]
                    w.block_loc(loc)
                    w.nat(pos)
                    w.nat_list(block_max_shared(loc))
                    w.nat(int(wt))
            elif kind == "peel_branch":
                w.nat(1)  # PeelNode.peelBranch
                b_str = nd["block"]
                pos = int(nd["position"])
                loc = block_to_loc[b_str]
                ms = block_max_shared(loc)
                n = len(b_str)
                reach = [k <= pos for k in range(n + 1)]
                P_in = prefix_phi(b_str, phi_in_char, d_in, p, b)
                cur_sp_in = canonical_space(basis_in, d_in, p)

                # Build child list with (nb, na, cidx)
                in_children_raw = nd["in_children"]
                child_entries: list[tuple[list[int], list[int], int, Any]] = []
                sp_to_child: dict[Any, int] = {}
                for cidx in in_children_raw:
                    c_rows = [[x % p for x in r] for r in nodes[cidx]["phi_in"]]
                    c_sp = canonical_space(c_rows, d_in, p)
                    # Find a vector in c_rows not in span(basis_in)
                    nb = None
                    for r in c_rows:
                        if any(reduce_vec(r, cur_sp_in, p)):
                            nb = r
                            break
                    if nb is None:
                        raise ValueError(f"peel_branch {idx} child {cidx} does not extend basis_in")
                    na = dual_for_extension(basis_in, nb, d_in, p)
                    sp_to_child[c_sp] = len(child_entries)
                    child_entries.append((nb, na, cidx, c_sp))

                # Build cover maps for all eligible crossing in-pairs
                pairs = eligible_crossing_pairs(whole, byte_cap, b_str, reach, ms)
                in_pairs = [(i, j) for (i, j) in pairs if all(ch not in s_out_set for ch in b_str[i:j])]
                cover_maps: list[tuple[int, int, int, int, list[int]]] = []
                for i, j in in_pairs:
                    diff = [(P_in[j][t] - P_in[i][t]) % p for t in range(d_in)]
                    ext_sp = extend_space(cur_sp_in, diff, p)
                    if ext_sp not in sp_to_child:
                        raise ValueError(f"peel_branch {idx}: in-pair ({i},{j}) extended space not in children")
                    ci = sp_to_child[ext_sp]
                    nb = child_entries[ci][0]
                    lam, coords = solve_span_step(basis_in, diff, nb, d_in, p)
                    cover_maps.append((i, j, ci, lam, coords))

                w.block_loc(loc)
                w.nat(pos)
                w.nat_list(ms)
                w.nat(len(child_entries))
                for nb, na, cidx, _ in child_entries:
                    w.nat_list(nb)
                    w.nat_list(na)
                    emit_peel_node(cidx, basis_in + [nb], s_out_set, alpha_in_letters, ker_in, phi_in_char, d_in)
                w.cover_map_list(cover_maps)
                oc = nd.get("out_child")
                if oc is None:
                    w.nat(0)
                else:
                    w.nat(1)
                    emit_peel_node(oc, basis_in, s_out_set, alpha_in_letters, ker_in, phi_in_char, d_in)
            else:
                raise ValueError(f"Unexpected PeelNode kind {kind} at node {idx}")

        # Helper: emit ProofNode recursively
        def emit_proof_node(idx: int, basis: list[list[int]]) -> None:
            nd = nodes[idx]
            kind = nd["kind"]
            if kind == "rank_leaf":
                w.nat(0)
            elif kind in ("stuck", "dag_stuck"):
                w.nat(1)  # ProofNode.stuckLeaf
                b_str = nd["block"]
                loc = block_to_loc[b_str]
                ms = block_max_shared(loc)
                n = len(b_str)
                if "reach" in nd:
                    reach = [bool(x) for x in nd["reach"]]
                else:
                    pos = int(nd["position"])
                    reach = [k <= pos for k in range(n + 1)]
                P = prefix_phi(b_str, phi_char, d, p, b)
                pairs = eligible_crossing_pairs(whole, byte_cap, b_str, reach, ms)
                diffs = [[(P[j][t] - P[i][t]) % p for t in range(d)] for (i, j) in pairs]
                annih = find_avoiding_annihilator(basis, diffs, d, p)
                w.block_loc(loc)
                w.bool_list(reach)
                w.nat_list(ms)
                w.nat_list(annih)
            elif kind in ("branch", "dag_branch"):
                w.nat(2)  # ProofNode.branchNode
                b_str = nd["block"]
                loc = block_to_loc[b_str]
                ms = block_max_shared(loc)
                n = len(b_str)
                if "reach" in nd:
                    reach = [bool(x) for x in nd["reach"]]
                else:
                    pos = int(nd["position"])
                    reach = [k <= pos for k in range(n + 1)]
                P = prefix_phi(b_str, phi_char, d, p, b)
                cur_sp = canonical_space(basis, d, p)

                child_entries: list[tuple[list[int], list[int], int, Any]] = []
                sp_to_child: dict[Any, int] = {}
                for cidx in nd["children"]:
                    c_rows = [[x % p for x in r] for r in nodes[cidx]["space"]]
                    c_sp = canonical_space(c_rows, d, p)
                    nb = None
                    for r in c_rows:
                        if any(reduce_vec(r, cur_sp, p)):
                            nb = r
                            break
                    if nb is None:
                        raise ValueError(f"branch {idx} child {cidx} does not extend basis")
                    na = dual_for_extension(basis, nb, d, p)
                    sp_to_child[c_sp] = len(child_entries)
                    child_entries.append((nb, na, cidx, c_sp))

                pairs = eligible_crossing_pairs(whole, byte_cap, b_str, reach, ms)
                cover_maps: list[tuple[int, int, int, int, list[int]]] = []
                for i, j in pairs:
                    diff = [(P[j][t] - P[i][t]) % p for t in range(d)]
                    ext_sp = extend_space(cur_sp, diff, p)
                    if ext_sp not in sp_to_child:
                        raise ValueError(f"branch {idx}: pair ({i},{j}) extended space not in children")
                    ci = sp_to_child[ext_sp]
                    nb = child_entries[ci][0]
                    lam, coords = solve_span_step(basis, diff, nb, d, p)
                    cover_maps.append((i, j, ci, lam, coords))

                w.block_loc(loc)
                w.bool_list(reach)
                w.nat_list(ms)
                w.nat(len(child_entries))
                for nb, na, cidx, _ in child_entries:
                    w.nat_list(nb)
                    w.nat_list(na)
                    emit_proof_node(cidx, basis + [nb])
                w.cover_map_list(cover_maps)
            elif kind in ("peel_branch", "peel_dual", "peel_frac_dual"):
                w.nat(3)  # ProofNode.peelNode
                cur_sp = canonical_space(basis, d, p)
                _, _, rr_b = rref_with_duals(basis, d, p)
                f_perp = kernel_from_rref(rr_b, d, p)
                s_out_chars = [c for c in letters if any(reduce_vec(phi_char[c], cur_sp, p))]
                s_out_set = set(s_out_chars)
                s_out_cps = [ord(c) for c in s_out_chars]
                s_out_annihs: list[list[int]] = []
                for c in s_out_chars:
                    pc = phi_char[c]
                    a = next((row for row in f_perp if sum(x * y for x, y in zip(row, pc)) % p != 0), None)
                    if a is None:
                        raise ValueError(f"peelNode {idx}: no annihilator for s_out char {c!r}")
                    s_out_annihs.append(a)
                s_in_chars = [c for c in letters if c not in s_out_set]
                col_in = {c: i for i, c in enumerate(s_in_chars)}
                b_in_blocks = [blk for blk in uniq_blocks if all(ch not in s_out_set for ch in blk)]
                b_in_locs = [block_to_loc[blk] for blk in b_in_blocks]
                b_in_vecs = [word_vec(blk, col_in, len(s_in_chars), p, b) for blk in b_in_blocks]
                chosen_in, duals_in, rr_in = rref_with_duals(b_in_vecs, len(s_in_chars), p)
                rank_blocks_in = [b_in_locs[i] for i in chosen_in]
                ker_in = kernel_from_rref(rr_in, len(s_in_chars), p)
                d_in = len(ker_in)
                phi_in_char = {c: [ker_in[t][col_in[c]] % p for t in range(d_in)] for c in s_in_chars}

                w.nat_list(s_out_cps)
                w.matrix(s_out_annihs)
                w.matrix(f_perp)
                w.nat_list([ord(c) for c in s_in_chars])
                w.block_loc_list(rank_blocks_in)
                w.matrix(duals_in)
                w.matrix(ker_in)
                emit_peel_node(idx, [], s_out_set, s_in_chars, ker_in, phi_in_char, d_in)
            else:
                raise ValueError(f"Unknown ProofNode kind {kind} at node {idx}")

        emit_proof_node(0, [])
        return w

    raise ValueError(f"Unsupported certificate schema: {schema!r}")


def main() -> int:
    if len(sys.argv) != 4:
        print("Usage: compile_witness.py <question.json> <cert.json|RANK> <out.sbw>", file=sys.stderr)
        return 2
    q_path = Path(sys.argv[1])
    c_arg = sys.argv[2]
    out_path = Path(sys.argv[3])
    q = json.loads(q_path.read_text(encoding="utf-8"))
    cert = None if c_arg == "RANK" else json.loads(Path(c_arg).read_text(encoding="utf-8"))
    w = compile_witness(q, cert)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    w.write(out_path)
    print(json.dumps({"compiled": True, "out": str(out_path), "bytes": out_path.stat().st_size}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
