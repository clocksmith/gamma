#!/usr/bin/env python3
"""Zero-shared-code, Python standard-library-only independent verifier for:
  1. `bits-defect-tree/v1` (pure defect-tree certificates from capacity-ladder-v1)
  2. `bits-hybrid-certificate/v1` (budgeted defect-tree + L0 / L1 / Lg Lemma-2 dual leaves)
  3. `bits-potential-certificate/v1` (standalone Lemma-2 integer potential lower bound:
     disjoint-position packing, root-LP dual, or Lagrangian dual)
  4. Legal dictionary replay under witness rule W2 (threshold 2, <= 160 UTF-8 bytes, no whole text)

Shares NO code with any solver or sibling repository module. Recomputes forced blocks,
exact eligible entries E, prime-field block rank r, kernel orthogonality, subspace
extensions, leaf entry sets P (L0 / L1 / Lg) from E, and exact integer potential charges
from scratch.

Usage:
    python3 -I verify_independent.py --instance corpus.json --certificate cert.json
    python3 -I verify_independent.py --self-test-seen
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import copy
import gzip
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

MAX_BYTES_W2 = 160
HARD_CAP_NODES = 5_000
HARD_CAP_JSON_BYTES = 2_000_000
HARD_CAP_VERIFY_SECONDS = 30.0


# --------------------------------------------------------------------------- Arithmetic
def is_prime(n: Any) -> bool:
    """Deterministic Miller-Rabin exact for all integers < 3.317e24."""
    if not isinstance(n, int) or isinstance(n, bool) or n < 2:
        return False
    small = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41)
    if n in small:
        return True
    for p in small:
        if n % p == 0:
            return False
    if n >= 3_317_044_064_679_887_385_961_981:
        return False
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in small:
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = (x * x) % n
            if x == n - 1:
                break
        else:
            return False
    return True


def rref_rows(rows: list[list[int]] | tuple[tuple[int, ...], ...], prime: int) -> tuple[tuple[int, ...], ...]:
    """Canonical reduced row echelon form as a sorted tuple of pivot-normalized rows."""
    basis: list[list[int]] = []
    pivots: list[int] = []
    for raw in rows:
        v = [x % prime for x in raw]
        for row, piv in zip(basis, pivots):
            if v[piv]:
                k = v[piv]
                v = [(a - k * b) % prime for a, b in zip(v, row)]
        piv = next((i for i, x in enumerate(v) if x), None)
        if piv is None:
            continue
        inv = pow(v[piv], prime - 2, prime)
        v = [(x * inv) % prime for x in v]
        for idx, row in enumerate(basis):
            if row[piv]:
                k = row[piv]
                basis[idx] = [(a - k * b) % prime for a, b in zip(row, v)]
        basis.append(v)
        pivots.append(piv)
    return tuple(sorted(tuple(r) for r in basis))


def rref_extend(
    space_basis: tuple[tuple[int, ...], ...],
    vec: tuple[int, ...],
    prime: int,
) -> tuple[tuple[int, ...], ...]:
    """Extend an already-RREF basis by one vector and return canonical sorted RREF tuple."""
    v = [x % prime for x in vec]
    pivots = [next(i for i, x in enumerate(r) if x) for r in space_basis]
    for row, piv in zip(space_basis, pivots):
        if v[piv]:
            k = v[piv]
            v = [(a - k * b) % prime for a, b in zip(v, row)]
    piv = next((i for i, x in enumerate(v) if x), None)
    if piv is None:
        return space_basis
    inv = pow(v[piv], prime - 2, prime)
    vt = tuple((x * inv) % prime for x in v)
    out: list[tuple[int, ...]] = []
    for row in space_basis:
        if row[piv]:
            k = row[piv]
            out.append(tuple((a - k * b) % prime for a, b in zip(row, vt)))
        else:
            out.append(row)
    out.append(vt)
    out.sort()
    return tuple(out)


def in_space(space_basis: tuple[tuple[int, ...], ...], vec: tuple[int, ...], prime: int) -> bool:
    v = [x % prime for x in vec]
    for row in space_basis:
        piv = next(i for i, x in enumerate(row) if x)
        if v[piv]:
            k = v[piv]
            v = [(a - k * b) % prime for a, b in zip(v, row)]
    return not any(v)


def _check_matrix_rows(rows: Any, width: int, prime: int, label: str) -> None:
    if not isinstance(rows, list):
        raise ValueError(f"{label} must be a list of rows")
    for idx, row in enumerate(rows):
        if not isinstance(row, list) or len(row) != width:
            raise ValueError(f"{label}[{idx}] must be a list of length {width}")
        for x in row:
            if not isinstance(x, int) or isinstance(x, bool) or not (0 <= x < prime):
                raise ValueError(f"{label}[{idx}] contains non-field entry {x!r}")


# --------------------------------------------------------------------------- Witness Rule W2
def compute_forced_blocks_w2(programs: list[str]) -> list[str]:
    """Deduplicated sorted forced blocks under witness rule W2 (threshold 2)."""
    bigram_docs: dict[str, set[int]] = defaultdict(set)
    for pidx, text in enumerate(programs):
        for i in range(len(text) - 1):
            bigram_docs[text[i : i + 2]].add(pidx)
    blocks: set[str] = set()
    for text in programs:
        start = 0
        for i in range(len(text) - 1):
            if len(bigram_docs[text[i : i + 2]]) < 2:
                blocks.add(text[start : i + 1])
                start = i + 1
        blocks.add(text[start:])
    return sorted(blocks)


def compute_eligible_w2(programs: list[str], max_bytes: int = MAX_BYTES_W2) -> set[str]:
    """Exact eligible entry set E under witness rule W2 via bounded suffix array (stdlib only)."""
    whole = set(programs)
    eligible: set[str] = {ch for p in programs for ch in p if ch not in whole}

    items: list[tuple[str, int, int]] = []
    for pidx, s in enumerate(programs):
        for i in range(len(s)):
            items.append((s[i : i + max_bytes], pidx, i))
    items.sort(key=lambda item: item[0])

    def lcp(a: str, b: str) -> int:
        lim = min(len(a), len(b))
        j = 0
        while j < lim and a[j] == b[j]:
            j += 1
        return j

    wit = [[0] * len(s) for s in programs]
    prev_diff = prev_suf = None
    prev_pid: int | None = None
    for suf, pidx, i in items:
        if prev_pid is not None and prev_pid != pidx:
            prev_diff = prev_suf
        if prev_diff is not None:
            v = lcp(suf, prev_diff)
            if v > wit[pidx][i]:
                wit[pidx][i] = v
        prev_suf, prev_pid = suf, pidx

    next_diff = next_suf = None
    next_pid: int | None = None
    for suf, pidx, i in reversed(items):
        if next_pid is not None and next_pid != pidx:
            next_diff = next_suf
        if next_diff is not None:
            v = lcp(suf, next_diff)
            if v > wit[pidx][i]:
                wit[pidx][i] = v
        next_suf, next_pid = suf, pidx

    for pidx, s in enumerate(programs):
        wrow = wit[pidx]
        n = len(s)
        for i in range(n):
            w = wrow[i]
            if w < 2:
                continue
            lim = min(n, i + w)
            b_bytes = len(s[i : i + 1].encode("utf-8"))
            for j in range(i + 2, lim + 1):
                b_bytes += len(s[j - 1 : j].encode("utf-8"))
                if b_bytes > max_bytes:
                    break
                sub = s[i:j]
                if sub not in whole:
                    eligible.add(sub)
    return eligible


def spells_text(text: str, by_first: dict[str, list[str]]) -> bool:
    n = len(text)
    reach = [False] * (n + 1)
    reach[0] = True
    for i in range(n):
        if not reach[i]:
            continue
        for tok in by_first.get(text[i], ()):
            end = i + len(tok)
            if end <= n and not reach[end] and text.startswith(tok, i):
                reach[end] = True
    return reach[n]


def verify_dictionary_w2(programs: list[str], dictionary: Any, *, eligible: set[str] | None = None) -> int:
    """Verify dictionary legality under W2 and exact spelling of every program. Returns |D|."""
    if not isinstance(dictionary, list) or not all(isinstance(x, str) and len(x) > 0 for x in dictionary):
        raise ValueError("dictionary must be a list of non-empty strings")
    if len(set(dictionary)) != len(dictionary):
        raise ValueError("dictionary contains duplicate entries")
    elig = compute_eligible_w2(programs) if eligible is None else eligible
    for tok in dictionary:
        if tok not in elig:
            raise ValueError(f"ineligible dictionary entry under W2: {tok!r}")
    by_first: dict[str, list[str]] = defaultdict(list)
    for tok in dictionary:
        by_first[tok[0]].append(tok)
    for idx, p in enumerate(programs):
        if not spells_text(p, by_first):
            raise ValueError(f"dictionary does not spell program {idx}")
    return len(dictionary)


# --------------------------------------------------------------------------- Lemma 2 Potential Checker
def verify_lemma2_potentials(
    blocks: list[str],
    allowed_entries: set[str],
    potentials_map: Any,
    budget_t: int,
) -> tuple[bool, int, int]:
    """Verify Lemma 2 for entry set P = allowed_entries against budget T.

    Either:
      - some block in `blocks` has no parse using entries of P (infeasible P), OR
      - `potentials_map` assigns exact finite integer potentials pi_b[0..|b|] to every block b
        in `blocks` (missing blocks default to all-zero potentials) such that:
            S_T < Pi,
        where Pi = sum_b (pi_b[|b|] - pi_b[0]) and S_T is the sum of the `budget_t` largest
        positive charges c_t = sum_{(b,i): b[i:i+|t|]==t} max(0, pi_b[i+|t|] - pi_b[i]) over t in P.

    Returns (True, S_T, Pi). Raises ValueError if invalid or S_T >= Pi.
    """
    if not isinstance(budget_t, int) or isinstance(budget_t, bool) or budget_t < 0:
        raise ValueError(f"invalid budget T={budget_t!r}")

    by_first: dict[str, list[str]] = defaultdict(list)
    for tok in allowed_entries:
        by_first[tok[0]].append(tok)

    # Unparseable-block shortcut (Lemma 3 second clause)
    if potentials_map is None:
        for b in blocks:
            if not spells_text(b, by_first):
                return True, 0, 1
        raise ValueError("leaf omitted potentials, yet every block is parseable by P")

    if not isinstance(potentials_map, dict):
        raise ValueError("potentials must be a dict mapping block string -> list of ints")

    block_set = set(blocks)
    for b_key in potentials_map:
        if b_key not in block_set:
            raise ValueError(f"potentials contain unknown block key: {b_key!r}")

    # Validate every provided potential array is exact ints of length len(b) + 1
    parsed_pots: dict[str, list[int]] = {}
    total_pi = 0
    for b in blocks:
        raw_pi = potentials_map.get(b)
        if raw_pi is None:
            continue
        if not isinstance(raw_pi, list) or len(raw_pi) != len(b) + 1:
            raise ValueError(f"potential array for block of len {len(b)} must have length {len(b) + 1}")
        for x in raw_pi:
            if not isinstance(x, int) or isinstance(x, bool):
                raise ValueError(f"non-integer potential value: {x!r}")
        parsed_pots[b] = raw_pi
        total_pi += raw_pi[-1] - raw_pi[0]

    # Compute exact charge c_t for EVERY occurrence of EVERY token t in P across ALL blocks
    # in O(sum(|b|) * max_len_by_first) rather than O(sum(|b|) * |P|)
    max_len_by_first: dict[str, int] = {}
    for tok in allowed_entries:
        ch0 = tok[0]
        tl = len(tok)
        if tl > max_len_by_first.get(ch0, 0):
            max_len_by_first[ch0] = tl

    charges: dict[str, int] = defaultdict(int)
    for b, pi in parsed_pots.items():
        n = len(b)
        for i in range(n):
            max_l = max_len_by_first.get(b[i], 0)
            if max_l == 0:
                continue
            pi_i = pi[i]
            hi = min(n, i + max_l)
            for end in range(i + 1, hi + 1):
                diff = pi[end] - pi_i
                if diff <= 0:
                    continue
                sub = b[i:end]
                if sub in allowed_entries:
                    charges[sub] += diff

    pos_charges = sorted((c for c in charges.values() if c > 0), reverse=True)
    s_t = sum(pos_charges[:budget_t])
    if s_t < total_pi:
        return True, s_t, total_pi
    raise ValueError(f"Lemma 2 failed: S_{budget_t}={s_t} >= Pi={total_pi}")


# --------------------------------------------------------------------------- Shared Algebraic Setup
def _verify_field_and_kernel(programs: list[str], cert: dict[str, Any]) -> dict[str, Any]:
    prime = cert.get("prime")
    base = cert.get("base")
    letters = cert.get("letters")
    kernel = cert.get("kernel")

    if not is_prime(prime):
        raise ValueError(f"modulus is not prime: {prime!r}")
    if not isinstance(base, int) or isinstance(base, bool) or not (1 <= base < prime):
        raise ValueError(f"base must be integer in [1, prime-1], got {base!r}")
    expected_letters = sorted(set("".join(programs)))
    if letters != expected_letters:
        raise ValueError("certificate alphabet does not match programs")
    _check_matrix_rows(kernel, len(letters), prime, "kernel")

    col = {ch: i for i, ch in enumerate(letters)}

    def vec_of(text: str) -> list[int]:
        v = [0] * len(letters)
        w = 1
        for ch in text:
            v[col[ch]] = (v[col[ch]] + w) % prime
            w = (w * base) % prime
        return v

    blocks = compute_forced_blocks_w2(programs)
    block_vecs = [vec_of(b) for b in blocks]
    rank = len(rref_rows(block_vecs, prime))
    d = len(letters) - rank
    if len(kernel) != d or len(rref_rows(kernel, prime)) != d:
        raise ValueError(f"kernel must have {d} linearly independent rows")
    for b, bv in zip(blocks, block_vecs):
        for row in kernel:
            if sum(x * y for x, y in zip(row, bv)) % prime != 0:
                raise ValueError("kernel row is not orthogonal to a forced block")

    phi_char = {ch: tuple(row[col[ch]] % prime for row in kernel) for ch in letters}
    eligible = compute_eligible_w2(programs)

    # Lazy phi(e) cache (only computed if an L0 or L1 leaf needs E(space))
    phi_eligible_box: dict[str, Any] = {"map": None}

    def get_phi_eligible() -> dict[str, tuple[int, ...]]:
        if phi_eligible_box["map"] is None:
            m: dict[str, tuple[int, ...]] = {}
            for e in eligible:
                if len(e) == 1:
                    m[e] = phi_char[e]
                else:
                    acc = [0] * d
                    w = 1
                    for ch in e:
                        pc = phi_char[ch]
                        for idx in range(d):
                            if pc[idx]:
                                acc[idx] = (acc[idx] + w * pc[idx]) % prime
                        w = (w * base) % prime
                    m[e] = tuple(acc)
            phi_eligible_box["map"] = m
        return phi_eligible_box["map"]

    prefixes: dict[str, list[list[int]]] = {}

    def block_prefix(block: str) -> list[list[int]]:
        if block not in prefixes:
            rows = [[0] * d]
            cur = [0] * d
            w = 1
            for ch in block:
                pc = phi_char[ch]
                cur = [(x + w * y) % prime for x, y in zip(cur, pc)]
                w = (w * base) % prime
                rows.append(cur)
            prefixes[block] = rows
        return prefixes[block]

    return {
        "prime": prime,
        "base": base,
        "letters": letters,
        "kernel": kernel,
        "d": d,
        "rank": rank,
        "blocks": blocks,
        "block_set": set(blocks),
        "whole": set(programs),
        "eligible": eligible,
        "get_phi_eligible": get_phi_eligible,
        "block_prefix": block_prefix,
    }


def _covering_spans_and_phis(
    alg: dict[str, Any],
    block: str,
    position: int,
) -> list[tuple[str, tuple[int, ...]]]:
    """Return every eligible entry e covering `position` in `block`, paired with its scaled phi(e)."""
    if not isinstance(block, str) or block not in alg["block_set"]:
        raise ValueError(f"invalid forced block {block!r}")
    if not isinstance(position, int) or isinstance(position, bool) or not (0 <= position < len(block)):
        raise ValueError(f"invalid position {position!r} for block length {len(block)}")
    prime = alg["prime"]
    eligible = alg["eligible"]
    whole = alg["whole"]
    pref = alg["block_prefix"](block)

    out: list[tuple[str, tuple[int, ...]]] = []
    # Multi-character substrings covering `position` (length bounded by MAX_BYTES_W2 chars)
    a_lo = max(0, position - MAX_BYTES_W2 + 1)
    for a in range(a_lo, position + 1):
        b_hi = min(len(block), a + MAX_BYTES_W2)
        for b in range(position + 1, b_hi + 1):
            if b - a <= 1:
                continue
            sub = block[a:b]
            if sub in eligible:
                vec = tuple((x - y) % prime for x, y in zip(pref[b], pref[a]))
                out.append((sub, vec))
    ch = block[position]
    if ch not in whole:
        vec = tuple((x - y) % prime for x, y in zip(pref[position + 1], pref[position]))
        out.append((ch, vec))
    return out


# --------------------------------------------------------------------------- Schema Verifiers
def verify_defect_tree_v1(programs: list[str], cert: dict[str, Any]) -> int:
    if cert.get("schema") != "bits-defect-tree/v1" or cert.get("rule") != "W2":
        raise ValueError("not a bits-defect-tree/v1 W2 certificate")
    refutes = cert.get("refutes")
    if not isinstance(refutes, int) or isinstance(refutes, bool):
        raise ValueError("refutes must be an integer")
    nodes = cert.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        raise ValueError("nodes must be a non-empty list")

    alg = _verify_field_and_kernel(programs, cert)
    prime, d, rank = alg["prime"], alg["d"], alg["rank"]

    for idx, node in enumerate(nodes):
        if not isinstance(node, dict):
            raise ValueError(f"node {idx} is not an object")
        _check_matrix_rows(node.get("space"), d, prime, f"node {idx} space")
        ch_list = node.get("children")
        if not isinstance(ch_list, list) or any(
            not isinstance(c, int) or isinstance(c, bool) or not (0 <= c < len(nodes)) for c in ch_list
        ):
            raise ValueError(f"node {idx}: invalid children list")
        sp = node.get("spare")
        if not isinstance(sp, int) or isinstance(sp, bool) or sp < 0:
            raise ValueError(f"node {idx}: invalid spare {sp!r}")

    if nodes[0]["space"] or nodes[0]["spare"] != refutes - rank or nodes[0]["spare"] < 0:
        raise ValueError("root must have empty space and spare == refutes - rank >= 0")

    spaces = [rref_rows(node["space"], prime) for node in nodes]

    for idx, node in enumerate(nodes):
        space = spaces[idx]
        spare = node["spare"]
        children: dict[tuple[tuple[int, ...], ...], int] = {}
        for ch_idx in node["children"]:
            if nodes[ch_idx]["spare"] != spare - 1:
                raise ValueError(f"node {idx}: child {ch_idx} does not have spare - 1")
            children[spaces[ch_idx]] = ch_idx

        seen_vecs: set[tuple[int, ...]] = set()
        for entry, vec in _covering_spans_and_phis(alg, node.get("block"), node.get("position")):
            if vec in seen_vecs:
                continue
            seen_vecs.add(vec)
            bigger = rref_extend(space, vec, prime)
            if bigger == space:
                raise ValueError(f"node {idx}: covering entry {entry!r} lies inside space")
            if spare > 0 and bigger not in children:
                raise ValueError(f"node {idx}: covering entry {entry!r} leads to missing child space")

    return refutes + 1


def verify_potential_cert_v1(programs: list[str], cert: dict[str, Any]) -> int:
    if cert.get("schema") != "bits-potential-certificate/v1" or cert.get("rule") != "W2":
        raise ValueError("not a bits-potential-certificate/v1 W2 certificate")
    refutes = cert.get("refutes")
    if not isinstance(refutes, int) or isinstance(refutes, bool) or refutes < 0:
        raise ValueError("refutes must be a non-negative integer")
    blocks = compute_forced_blocks_w2(programs)
    eligible = compute_eligible_w2(programs)
    verify_lemma2_potentials(blocks, eligible, cert.get("potentials"), refutes)
    return refutes + 1


def verify_hybrid_cert_v1(programs: list[str], cert: dict[str, Any]) -> int:
    """Verify `bits-hybrid-certificate/v1` under O2 (single root T) and O4 (recompute P from E)."""
    if cert.get("schema") != "bits-hybrid-certificate/v1" or cert.get("rule") != "W2":
        raise ValueError("not a bits-hybrid-certificate/v1 W2 certificate")
    refutes = cert.get("refutes")
    if not isinstance(refutes, int) or isinstance(refutes, bool) or refutes < 0:
        raise ValueError("refutes (T) must be a non-negative integer")
    nodes = cert.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        raise ValueError("nodes must be a non-empty list")

    alg = _verify_field_and_kernel(programs, cert)
    prime, d, rank = alg["prime"], alg["d"], alg["rank"]
    blocks = alg["blocks"]
    eligible = alg["eligible"]
    get_phi_eligible = alg["get_phi_eligible"]

    for idx, node in enumerate(nodes):
        if not isinstance(node, dict):
            raise ValueError(f"node {idx} must be a dict")
        _check_matrix_rows(node.get("space"), d, prime, f"node {idx} space")
        sp = node.get("spare")
        if not isinstance(sp, int) or isinstance(sp, bool) or sp < 0:
            raise ValueError(f"node {idx}: invalid spare {sp!r}")

    if nodes[0]["space"] or nodes[0]["spare"] != refutes - rank or nodes[0]["spare"] < 0:
        raise ValueError("root must have empty space and spare == refutes - rank >= 0")

    spaces = [rref_rows(node["space"], prime) for node in nodes]

    # Pre-cache E(space) for spaces encountered in leaves
    e_of_space_cache: dict[tuple[tuple[int, ...], ...], set[str]] = {}

    def entries_in_space(sp_basis: tuple[tuple[int, ...], ...]) -> set[str]:
        if sp_basis not in e_of_space_cache:
            phi_eligible = get_phi_eligible()
            e_of_space_cache[sp_basis] = {
                e for e, phi in phi_eligible.items() if in_space(sp_basis, phi, prime)
            }
        return e_of_space_cache[sp_basis]

    # Verify reachability from root (0) and ensure DAG/tree acyclicity (spare strictly decreases)
    visited: set[int] = set()
    stack = [0]
    while stack:
        idx = stack.pop()
        if idx in visited:
            continue
        visited.add(idx)
        node = nodes[idx]
        kind = node.get("kind")
        space = spaces[idx]
        spare = node["spare"]

        if kind == "stuck":
            if spare != 0:
                raise ValueError(f"node {idx}: stuck leaf requires spare == 0, got {spare}")
            for entry, vec in _covering_spans_and_phis(alg, node.get("block"), node.get("position")):
                if rref_extend(space, vec, prime) == space:
                    raise ValueError(f"node {idx}: stuck leaf entry {entry!r} lies inside space")

        elif kind == "branch":
            if spare <= 0:
                raise ValueError(f"node {idx}: branch node requires spare >= 1, got {spare}")
            ch_list = node.get("children")
            if not isinstance(ch_list, list) or not ch_list:
                raise ValueError(f"node {idx}: branch node requires non-empty children list")
            children: dict[tuple[tuple[int, ...], ...], int] = {}
            for ch_idx in ch_list:
                if not isinstance(ch_idx, int) or isinstance(ch_idx, bool) or not (0 <= ch_idx < len(nodes)):
                    raise ValueError(f"node {idx}: invalid child index {ch_idx!r}")
                if nodes[ch_idx]["spare"] != spare - 1:
                    raise ValueError(f"node {idx}: child {ch_idx} spare != {spare - 1}")
                children[spaces[ch_idx]] = ch_idx
                stack.append(ch_idx)
            seen_vecs: set[tuple[int, ...]] = set()
            for entry, vec in _covering_spans_and_phis(alg, node.get("block"), node.get("position")):
                if vec in seen_vecs:
                    continue
                seen_vecs.add(vec)
                bigger = rref_extend(space, vec, prime)
                if bigger == space:
                    raise ValueError(f"node {idx}: branch entry {entry!r} lies inside space")
                if bigger not in children:
                    raise ValueError(f"node {idx}: branch entry {entry!r} leads to missing child space")

        elif kind == "L0":
            if spare != 0:
                raise ValueError(f"node {idx}: L0 leaf requires spare == 0, got {spare}")
            p_set = entries_in_space(space)
            verify_lemma2_potentials(blocks, p_set, node.get("potentials"), refutes)

        elif kind == "L1":
            if spare != 1:
                raise ValueError(f"node {idx}: L1 leaf requires spare == 1, got {spare}")
            # Independently verify uncoverability at (block, position) AND compute union P from E (O4)
            child_spaces: set[tuple[tuple[int, ...], ...]] = set()
            seen_vecs = set()
            for entry, vec in _covering_spans_and_phis(alg, node.get("block"), node.get("position")):
                if vec in seen_vecs:
                    continue
                seen_vecs.add(vec)
                bigger = rref_extend(space, vec, prime)
                if bigger == space:
                    raise ValueError(f"node {idx}: L1 occurrence entry {entry!r} lies inside space (not uncoverable)")
                child_spaces.add(bigger)
            p_union: set[str] = set()
            for csp in child_spaces:
                p_union |= entries_in_space(csp)
            verify_lemma2_potentials(blocks, p_union, node.get("potentials"), refutes)

        elif kind == "Lg":
            verify_lemma2_potentials(blocks, eligible, node.get("potentials"), refutes)

        else:
            raise ValueError(f"node {idx}: unknown node kind {kind!r}")

    return refutes + 1


def verify_certificate(programs: list[str], cert: dict[str, Any], *, enforce_caps: bool = False) -> dict[str, Any]:
    """Verify any supported BITS certificate schema, recording exact wall time, byte size, and nodes."""
    t0 = time.perf_counter()
    raw_bytes = len(json.dumps(cert, separators=(",", ":")).encode("utf-8"))
    schema = cert.get("schema")
    if schema == "bits-defect-tree/v1":
        node_count = len(cert.get("nodes", []))
        bound = verify_defect_tree_v1(programs, cert)
    elif schema == "bits-hybrid-certificate/v1":
        node_count = len(cert.get("nodes", []))
        bound = verify_hybrid_cert_v1(programs, cert)
    elif schema == "bits-potential-certificate/v1":
        node_count = 1
        bound = verify_potential_cert_v1(programs, cert)
    else:
        raise ValueError(f"unsupported certificate schema: {schema!r}")
    dt = time.perf_counter() - t0
    within_caps = (
        node_count <= HARD_CAP_NODES
        and raw_bytes <= HARD_CAP_JSON_BYTES
        and dt <= HARD_CAP_VERIFY_SECONDS
    )
    if enforce_caps and not within_caps:
        raise ValueError(
            f"certificate exceeds hard caps: nodes={node_count} (cap {HARD_CAP_NODES}), "
            f"bytes={raw_bytes} (cap {HARD_CAP_JSON_BYTES}), verify_s={dt:.3f} (cap {HARD_CAP_VERIFY_SECONDS})"
        )
    return {
        "valid": True,
        "schema": schema,
        "certified_lower_bound": bound,
        "nodes": node_count,
        "canonical_json_bytes": raw_bytes,
        "verify_seconds": round(dt, 6),
        "within_hard_caps": within_caps,
    }


def _self_test_seen() -> int:
    """Verify agreement with capacity-ladder-v1/check_certificate.py on all stored certs + 4 tampered copies."""
    here = Path(__file__).resolve().parent
    ladder_dir = here.parent / "capacity-ladder-v1"
    sys.path.insert(0, str(ladder_dir))
    import check_certificate  # noqa: E402
    import real_corpora  # noqa: E402

    sets = real_corpora.corpora()
    stored = json.loads((ladder_dir / "real-corpora.json").read_text(encoding="utf-8"))["corpora"]

    checked = 0
    for name, progs in sets.items():
        row = stored[name]
        if row.get("dictionary") is not None:
            d_sz = verify_dictionary_w2(progs, row["dictionary"])
            assert d_sz == len(row["dictionary"])
        cert_path = ladder_dir / "certificates" / (name.replace("/", "-") + ".json")
        if row.get("certificateStored"):
            cert = json.loads(cert_path.read_text(encoding="utf-8"))
            ref_bound = check_certificate.check(progs, cert)
            our = verify_certificate(progs, cert)
            assert our["certified_lower_bound"] == ref_bound == row["lowerBound"], (name, our, ref_bound)
            checked += 1
            print(
                f"[PASS] {name:18s} bound={our['certified_lower_bound']} nodes={our['nodes']} "
                f"bytes={our['canonical_json_bytes']} verify_s={our['verify_seconds']:.4f} caps={our['within_hard_caps']}"
            )

    # 4 tampered copies of A08 MUST be rejected by BOTH verifiers
    progs_a08 = sets["families/A08"]
    good_a08 = json.loads((ladder_dir / "certificates" / "families-A08.json").read_text(encoding="utf-8"))
    for kind in ("kernel entry", "kernel row", "child", "one more level"):
        bad = copy.deepcopy(good_a08)
        if kind == "kernel entry":
            bad["kernel"][0][0] = (bad["kernel"][0][0] + 1) % bad["prime"]
        elif kind == "kernel row":
            bad["kernel"] = bad["kernel"][:-1]
        elif kind == "child":
            n = next(i for i, node in enumerate(bad["nodes"]) if len(node["children"]) > 1)
            bad["nodes"][n]["children"] = bad["nodes"][n]["children"][:-1]
        else:
            bad["refutes"] += 1
            bad["nodes"][0]["spare"] += 1
        rejected_ours = False
        try:
            verify_certificate(progs_a08, bad)
        except ValueError:
            rejected_ours = True
        assert rejected_ours, f"Failed to reject tampered A08 ({kind})"
        print(f"[PASS] rejected tampered A08 ({kind})")

    print(f"SELF-TEST OK: {checked} stored ladder certificates matched check_certificate.py + 4 tampered copies rejected")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--instance", type=Path, help="JSON file with {'programs': [...]}")
    parser.add_argument("--certificate", type=Path, help="Certificate JSON (or .json.gz)")
    parser.add_argument("--dictionary", type=Path, help="Optional JSON list of dictionary entries")
    parser.add_argument("--enforce-caps", action="store_true", help="Fail if hard caps are exceeded")
    parser.add_argument("--self-test-seen", action="store_true", help="Verify against stored seen ladder certs + 4 tampered A08 copies")
    args = parser.parse_args()

    if args.self_test_seen:
        return _self_test_seen()
    if args.instance is None:
        parser.error("Provide --instance or --self-test-seen")
    programs = json.loads(args.instance.read_text(encoding="utf-8"))["programs"]
    out: dict[str, Any] = {}
    if args.certificate is not None:
        raw = gzip.decompress(args.certificate.read_bytes()) if args.certificate.suffix == ".gz" else args.certificate.read_bytes()
        cert = json.loads(raw.decode("utf-8"))
        out["certificate"] = verify_certificate(programs, cert, enforce_caps=args.enforce_caps)
    if args.dictionary is not None:
        d = json.loads(args.dictionary.read_text(encoding="utf-8"))
        out["dictionary_size"] = verify_dictionary_w2(programs, d)
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
