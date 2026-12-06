#!/usr/bin/env python3
"""Standalone clean-room verifier for `bits-peel-certificate/v1` proofs.

Imports ZERO code from `peel_solver.py` or any solver module. Recomputes
alphabet, forced cuts, prime-field rank, kernel orthogonality/independence,
exact shared substring bounds, subspace extensions, secondary rank/kernels,
and pairwise-unco-coverable packings directly from raw source files and rule.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from typing import Any

HARD_CAP_NODES = 5_000
HARD_CAP_JSON_BYTES = 2_000_000
CAP_160 = 160


class VerificationError(ValueError):
    """Raised when a certificate fails any independent structural or algebraic check."""


def _is_prime(n: int) -> bool:
    if n < 3 or n % 2 == 0:
        return n == 2
    d = 3
    while d * d <= n:
        if n % d == 0:
            return False
        d += 2
    return True


def _cr_forced_blocks_w2(programs: list[str]) -> list[str]:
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


def _cr_rref(vectors: list[list[int]], prime: int) -> dict[int, list[int]]:
    basis: dict[int, list[int]] = {}
    for raw in vectors:
        v = [x % prime for x in raw]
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


def _cr_canonical_space(rows: list[list[int]], width: int, prime: int) -> tuple[tuple[int, tuple[int, ...]], ...]:
    if any(len(r) != width for r in rows):
        raise VerificationError("Space row dimension mismatch")
    rr = _cr_rref(rows, prime)
    return tuple((piv, tuple(row)) for piv, row in sorted(rr.items()))


def _cr_reduce(vec: tuple[int, ...] | list[int], space: tuple[tuple[int, tuple[int, ...]], ...], prime: int) -> tuple[int, ...]:
    v = [x % prime for x in vec]
    for piv, row in space:
        vp = v[piv]
        if vp:
            v = [(a - vp * b) % prime for a, b in zip(v, row)]
    return tuple(v)


def _cr_extend(
    space: tuple[tuple[int, tuple[int, ...]], ...],
    vec: tuple[int, ...],
    prime: int,
) -> tuple[tuple[int, tuple[int, ...]], ...]:
    v = list(_cr_reduce(vec, space, prime))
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


def _cr_verify_rank_and_kernel(
    blocks: list[str],
    letters: list[str],
    prime: int,
    base: int,
    kernel: list[list[int]],
    expected_r: int | None = None,
) -> tuple[int, dict[str, tuple[int, ...]]]:
    col = {c: i for i, c in enumerate(letters)}
    bvecs: list[list[int]] = []
    for b in blocks:
        if not b:
            continue
        v = [0] * len(letters)
        w = 1
        for ch in b:
            v[col[ch]] = (v[col[ch]] + w) % prime
            w = (w * base) % prime
        bvecs.append(v)
    rr = _cr_rref(bvecs, prime)
    rank = len(rr)
    if expected_r is not None and rank != expected_r:
        raise VerificationError(f"Expected rank {expected_r}, recomputed {rank}")
    d = len(letters) - rank
    if len(kernel) != d:
        raise VerificationError(f"Kernel row count {len(kernel)} != nullity {d}")
    for row in kernel:
        if len(row) != len(letters):
            raise VerificationError("Kernel vector length != alphabet")
    # Confirm linear independence of kernel rows
    k_rr = _cr_rref(kernel, prime)
    if len(k_rr) != d:
        raise VerificationError("Kernel rows are linearly dependent")
    # Confirm every kernel row is orthogonal to every block vector
    for z in kernel:
        for bvec in bvecs:
            dot = sum(a * b for a, b in zip(z, bvec)) % prime
            if dot != 0:
                raise VerificationError("Kernel row is not orthogonal to block vector")
    phi_char = {c: tuple(z[col[c]] % prime for z in kernel) for c in letters}
    return rank, phi_char


def _cr_shared_max_lengths(programs: list[str], byte_cap: int | None) -> list[list[int]]:
    """Clean-room O(N log N) exact shared length finder using suffix array + Kasai LCP."""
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

    rpos = [0] * n
    for pos, suf in enumerate(sa):
        rpos[suf] = pos
    lcp = [0] * n
    h = 0
    for i in range(n):
        pos = rpos[i]
        if pos == 0:
            h = 0
            continue
        j = sa[pos - 1]
        while i + h < n and j + h < n and seq[i + h] == seq[j + h]:
            h += 1
        lcp[pos] = h
        if h > 0:
            h -= 1

    left = [0] * n
    for pos in range(1, n):
        if owners[sa[pos]] != owners[sa[pos - 1]]:
            left[pos] = lcp[pos]
        else:
            left[pos] = min(left[pos - 1], lcp[pos])

    right = [0] * n
    for pos in range(n - 2, -1, -1):
        if owners[sa[pos]] != owners[sa[pos + 1]]:
            right[pos] = lcp[pos + 1]
        else:
            right[pos] = min(right[pos + 1], lcp[pos + 1])

    out: list[list[int]] = []
    for pid, s in enumerate(programs):
        base_o = offs[pid]
        slen = len(s)
        row = [0] * slen
        for i in range(slen):
            pos = rpos[base_o + i]
            lim = min(slen - i, max(left[pos], right[pos]))
            if byte_cap is not None and lim > 0:
                bb = 0
                j = i
                end_i = i + lim
                while j < end_i:
                    cb = len(s[j].encode("utf-8"))
                    if bb + cb > byte_cap:
                        break
                    bb += cb
                    j += 1
                lim = j - i
            row[i] = lim
        out.append(row)
    return out


def verify_peel_certificate(
    programs: list[str],
    cert: dict[str, Any],
    *,
    expected_rule: str | None = None,
    enforce_caps: bool = True,
) -> dict[str, Any]:
    """Independently verify a `bits-peel-certificate/v1` proof tree/DAG.

    Raises `VerificationError` on any violation; returns verification summary dict.
    """
    t0 = time.perf_counter()
    if not isinstance(cert, dict):
        raise VerificationError("Certificate must be a dict")
    if cert.get("schema") != "bits-peel-certificate/v1":
        raise VerificationError(f"Unsupported schema: {cert.get('schema')}")
    rule = cert.get("rule")
    if rule not in ("W2_cap160", "W2_uncapped"):
        raise VerificationError(f"Invalid rule: {rule}")
    if expected_rule is not None and rule != expected_rule:
        raise VerificationError(f"Rule mismatch: expected {expected_rule}, got {rule}")
    byte_cap = CAP_160 if rule == "W2_cap160" else None

    canon_bytes = len(json.dumps(cert, separators=(",", ":")).encode("utf-8"))
    nodes = cert.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        raise VerificationError("Certificate nodes missing or empty")
    if enforce_caps:
        if len(nodes) > HARD_CAP_NODES:
            raise VerificationError(f"Node count {len(nodes)} exceeds cap {HARD_CAP_NODES}")
        if canon_bytes > HARD_CAP_JSON_BYTES:
            raise VerificationError(f"Bytes {canon_bytes} exceeds cap {HARD_CAP_JSON_BYTES}")

    prime = cert.get("prime")
    base = cert.get("base")
    if not isinstance(prime, int) or not _is_prime(prime):
        raise VerificationError(f"Invalid prime: {prime}")
    if not isinstance(base, int) or not (1 <= base < prime):
        raise VerificationError(f"Invalid base: {base}")

    recomputed_letters = sorted(set("".join(programs)))
    if cert.get("letters") != recomputed_letters:
        raise VerificationError("Letters mismatch vs input files")

    blocks = _cr_forced_blocks_w2(programs)
    block_set = set(blocks)
    whole = set(programs)

    kernel = cert.get("kernel")
    if not isinstance(kernel, list):
        raise VerificationError("Kernel missing")
    rank, phi_char = _cr_verify_rank_and_kernel(blocks, recomputed_letters, prime, base, kernel)
    d = len(recomputed_letters) - rank
    zero = (0,) * d

    wit = _cr_shared_max_lengths(programs, byte_cap=byte_cap)
    block_max_j: dict[str, list[int]] = {}
    for b in blocks:
        n = len(b)
        pidx, poff = next((pi, pr.find(b)) for pi, pr in enumerate(programs) if b in pr)
        wrow = wit[pidx]
        block_max_j[b] = [min(n, i + wrow[poff + i]) for i in range(n)]

    # Prefix outer phi cache per block
    block_prefix_cache: dict[str, list[tuple[int, ...]]] = {}

    def get_block_prefix(b: str) -> list[tuple[int, ...]]:
        if b not in block_prefix_cache:
            P = [(0,) * d]
            cur = [0] * d
            w = 1
            for ch in b:
                pc = phi_char[ch]
                if any(pc):
                    for idx in range(d):
                        if pc[idx]:
                            cur[idx] = (cur[idx] + w * pc[idx]) % prime
                w = (w * base) % prime
                P.append(tuple(cur))
            block_prefix_cache[b] = P
        return block_prefix_cache[b]

    # Secondary context cache indexed by outer canonical `space`
    sec_ctx_cache: dict[tuple[tuple[int, tuple[int, ...]], ...], dict[str, Any]] = {}

    def get_sec_ctx(space: tuple[tuple[int, tuple[int, ...]], ...]) -> dict[str, Any]:
        if space not in sec_ctx_cache:
            s_out = {c for c in recomputed_letters if any(_cr_reduce(phi_char[c], space, prime))}
            s_in = sorted(c for c in recomputed_letters if c not in s_out)
            b_in = [b for b in blocks if not any(c in s_out for c in b)]
            r_in = None
            phi_in_char = None
            sec_ctx_cache[space] = {
                "singles_out": s_out,
                "singles_in": s_in,
                "b_in": b_in,
                "verified_r_in": r_in,
                "phi_in_char": phi_in_char,
            }
        return sec_ctx_cache[space]

    root = nodes[0]
    root_space = _cr_canonical_space(root.get("space", []), d, prime)
    if root_space:
        raise VerificationError("Root space must be empty (0-dimensional)")
    root_spare = root.get("spare")
    if not isinstance(root_spare, int) or root_spare < 0:
        raise VerificationError(f"Invalid root spare: {root_spare}")
    refutes = cert.get("refutes")
    if refutes != rank + root_spare:
        raise VerificationError(f"Root refutes={refutes} != rank({rank}) + root_spare({root_spare})")
    if "lowerBound" in cert and cert["lowerBound"] != refutes + 1:
        raise VerificationError("lowerBound != refutes + 1")

    def covers_with_phi_in_space(
        b: str,
        pos: int,
        space: tuple[tuple[int, tuple[int, ...]], ...],
    ) -> tuple[bool, set[tuple[tuple[int, tuple[int, ...]], ...]]]:
        """Exact clean-room check of all legal shared covers (and single char) over (b, pos)."""
        ch = b[pos]
        c_vec = phi_char[ch]
        if not any(_cr_reduce(c_vec, space, prime)):
            return True, set()
        ext_dirs: set[tuple[tuple[int, tuple[int, ...]], ...]] = set()
        if ch not in whole:
            ext_dirs.add(_cr_extend(space, c_vec, prime))
        else:
            # Wait: single Unicode code points are exempt from whole/sharing in PREREGISTRATION wording,
            # though standard singletons != whole in all multi-char files; include singletons unconditionally.
            ext_dirs.add(_cr_extend(space, c_vec, prime))
        P = get_block_prefix(b)
        mja = block_max_j[b]
        n = len(b)
        inv_b = pow(base, prime - 2, prime)
        # Precompute redP[k] around [0..n]
        redP = [_cr_reduce(pk, space, prime) for pk in P]
        # Every i <= pos < j with j <= mja[i], j-i >= 2, b[i:j] not in whole:
        # compute phi(b[i:j]) = base^{-i} * (P[j] - P[i]) mod prime -> check reduce == 0!
        # Wait: phi(e) in space iff redP[i] == redP[j]!
        # Check that exact condition and compute extended space using normalized diff!
        pow_inv_i = 1
        for i in range(0, pos + 1):
            mj = mja[i]
            if mj > pos:
                rpi = redP[i]
                for j in range(max(pos + 1, i + 2), mj + 1):
                    if b[i:j] in whole:
                        continue
                    if rpi == redP[j]:
                        return True, set()
                    diff = tuple((P[j][k_] - P[i][k_]) % prime for k_ in range(d))
                    # Note: scaling diff by inv_base^i spans the same line over F_prime; compute exact canonical
                    scaled = tuple((val * pow_inv_i) % prime for val in diff)
                    ext_dirs.add(_cr_extend(space, scaled, prime))
            pow_inv_i = (pow_inv_i * inv_b) % prime
        return False, ext_dirs

    def eout_covers_any(b: str, pos: int, space: tuple[tuple[int, tuple[int, ...]], ...], singles_out: set[str]) -> bool:
        """True iff any legal entry e in E_out(space) covers (b, pos)."""
        P = get_block_prefix(b)
        redP = [_cr_reduce(pk, space, prime) for pk in P]
        mja = block_max_j[b]
        n = len(b)
        pref_out = [0] * (n + 1)
        for k in range(n):
            pref_out[k + 1] = pref_out[k] + (1 if b[k] in singles_out else 0)
        for i in range(0, pos + 1):
            mj = mja[i]
            if mj <= pos:
                continue
            rpi = redP[i]
            po_i = pref_out[i]
            for j in range(max(pos + 1, i + 2), mj + 1):
                if pref_out[j] == po_i:
                    continue
                if rpi != redP[j]:
                    continue
                if b[i:j] not in whole:
                    return True
        return False

    def ein_covers_and_dirs(
        b: str,
        pos: int,
        singles_out: set[str],
        phi_in_char: dict[str, tuple[int, ...]],
        phi_in_sub: tuple[tuple[int, tuple[int, ...]], ...],
        d_in: int,
    ) -> tuple[bool, set[tuple[tuple[int, tuple[int, ...]], ...]]]:
        """Exact clean-room check of all legal E_in(space) covers over (b, pos)."""
        ch = b[pos]
        if ch in singles_out:
            raise VerificationError("peel_branch target char lies in singles_out")
        c_vec = phi_in_char[ch]
        if not any(_cr_reduce(c_vec, phi_in_sub, prime)):
            return True, set()
        ext_dirs: set[tuple[tuple[int, tuple[int, ...]], ...]] = {_cr_extend(phi_in_sub, c_vec, prime)}

        # E_in(space) entries cannot contain any char of singles_out -> bounded to contiguous S_in stretch!
        n = len(b)
        seg_l = pos
        while seg_l > 0 and b[seg_l - 1] not in singles_out:
            seg_l -= 1
        seg_r = pos + 1
        while seg_r < n and b[seg_r] not in singles_out:
            seg_r += 1

        # Compute phi_in prefix over b[seg_l : seg_r]
        P_in: list[tuple[int, ...]] = [(0,) * d_in]
        cur = [0] * d_in
        w = 1
        for k in range(seg_l, seg_r):
            pc = phi_in_char[b[k]]
            if any(pc):
                for idx in range(d_in):
                    if pc[idx]:
                        cur[idx] = (cur[idx] + w * pc[idx]) % prime
            w = (w * base) % prime
            P_in.append(tuple(cur))
        redP_in = [_cr_reduce(pk, phi_in_sub, prime) for pk in P_in]
        mja = block_max_j[b]
        inv_b = pow(base, prime - 2, prime)
        pow_inv = 1
        for i in range(seg_l, pos + 1):
            ri = i - seg_l
            mj = min(seg_r, mja[i])
            if mj > pos:
                rpi = redP_in[ri]
                for j in range(max(pos + 1, i + 2), mj + 1):
                    if b[i:j] in whole:
                        continue
                    rj = j - seg_l
                    if rpi == redP_in[rj]:
                        return True, set()
                    diff = tuple((P_in[rj][k_] - P_in[ri][k_]) % prime for k_ in range(d_in))
                    scaled = tuple((val * pow_inv) % prime for val in diff)
                    ext_dirs.add(_cr_extend(phi_in_sub, scaled, prime))
            pow_inv = (pow_inv * inv_b) % prime
        return False, ext_dirs

    def check_no_eout_cocover(
        packing_occs: list[tuple[str, int]],
        space: tuple[tuple[int, tuple[int, ...]], ...],
        singles_out: set[str],
    ) -> None:
        """Verify NO single legal entry e in E_out(space) covers >= 2 distinct occs in packing_occs."""
        seen_hashes: dict[bytes, tuple[int, str, int, int]] = {}
        # Cache pref_out & redP per block touched by packing_occs
        block_meta: dict[str, tuple[list[tuple[int, ...]], list[int]]] = {}
        for occ_idx, (b_str, pos) in enumerate(packing_occs):
            if b_str not in block_meta:
                P = get_block_prefix(b_str)
                redP = [_cr_reduce(pk, space, prime) for pk in P]
                n = len(b_str)
                pref_out = [0] * (n + 1)
                for k in range(n):
                    pref_out[k + 1] = pref_out[k] + (1 if b_str[k] in singles_out else 0)
                block_meta[b_str] = (redP, pref_out)
            redP, pref_out = block_meta[b_str]
            mja = block_max_j[b_str]
            for i in range(0, pos + 1):
                mj = mja[i]
                if mj <= pos:
                    continue
                rpi = redP[i]
                po_i = pref_out[i]
                for j in range(max(pos + 1, i + 2), mj + 1):
                    if pref_out[j] == po_i:
                        continue
                    if rpi != redP[j]:
                        continue
                    sub = b_str[i:j]
                    if sub in whole:
                        continue
                    dig = hashlib.blake2b(sub.encode("utf-8"), digest_size=16).digest()
                    prev = seen_hashes.get(dig)
                    if prev is None:
                        seen_hashes[dig] = (occ_idx, b_str, i, j)
                    else:
                        p_occ, pb, pi, pj = prev
                        if p_occ != occ_idx and pb[pi:pj] == sub:
                            raise VerificationError(
                                f"Co-cover detected in packing between occ {p_occ} and {occ_idx} via entry of len {len(sub)}"
                            )

    # Iterative/recursive DAG verification preserving exact outer (space, spare) and peel (phi_in, f_out)
    # Note: Memoize ONLY exact (node_idx, space, spare, phi_in, f_out_frozenset) — safe because DAG has no cycles!
    verified_states: set[tuple[int, Any, int, Any, frozenset[tuple[str, int]]]] = set()
    active: set[int] = set()
    visited_nodes: set[int] = set()

    def verify_node(
        idx: int,
        exp_space: tuple[tuple[int, tuple[int, ...]], ...],
        exp_spare: int,
        exp_phi_in: tuple[tuple[int, tuple[int, ...]], ...] | None,
        f_out_extra: frozenset[tuple[str, int]],
    ) -> None:
        if not isinstance(idx, int) or not (0 <= idx < len(nodes)):
            raise VerificationError(f"Invalid node index: {idx}")
        if idx in active:
            raise VerificationError(f"Cycle detected at node {idx}")
        state_key = (idx, exp_space, exp_spare, exp_phi_in, f_out_extra)
        if state_key in verified_states:
            return

        active.add(idx)
        visited_nodes.add(idx)
        nd = nodes[idx]
        kind = nd.get("kind")
        nd_space = _cr_canonical_space(nd.get("space", []), d, prime)
        if nd_space != exp_space:
            raise VerificationError(f"Node {idx} space mismatch")
        if nd.get("spare") != exp_spare:
            raise VerificationError(f"Node {idx} spare mismatch")

        if kind == "stuck":
            if exp_spare != 0:
                raise VerificationError(f"stuck leaf {idx} has spare={exp_spare} != 0")
            b = nd.get("block")
            pos = nd.get("position")
            if b not in block_set or not isinstance(pos, int) or not (0 <= pos < len(b)):
                raise VerificationError(f"stuck leaf {idx} invalid (block, pos)")
            is_cov, _ = covers_with_phi_in_space(b, pos, exp_space)
            if is_cov:
                raise VerificationError(f"stuck leaf {idx} position IS covered in space")

        elif kind == "branch":
            if exp_spare < 1:
                raise VerificationError(f"branch node {idx} has spare={exp_spare} < 1")
            b = nd.get("block")
            pos = nd.get("position")
            if b not in block_set or not isinstance(pos, int) or not (0 <= pos < len(b)):
                raise VerificationError(f"branch node {idx} invalid (block, pos)")
            is_cov, req_dirs = covers_with_phi_in_space(b, pos, exp_space)
            if is_cov:
                raise VerificationError(f"branch node {idx} position is already covered in space")
            children = nd.get("children")
            if not isinstance(children, list) or not children:
                raise VerificationError(f"branch node {idx} missing children")
            child_spaces: set[tuple[tuple[int, tuple[int, ...]], ...]] = set()
            for cidx in children:
                if not isinstance(cidx, int) or not (0 <= cidx < len(nodes)):
                    raise VerificationError(f"Invalid child index {cidx} at node {idx}")
                csp = _cr_canonical_space(nodes[cidx].get("space", []), d, prime)
                child_spaces.add(csp)
                verify_node(cidx, csp, exp_spare - 1, None, frozenset())
            if not req_dirs.issubset(child_spaces):
                raise VerificationError(f"branch node {idx} misses required child subspace(s)")

        elif kind in ("peel_branch", "peel_dual"):
            if exp_spare != 0:
                raise VerificationError(f"{kind} node {idx} has spare={exp_spare} != 0")
            sc = get_sec_ctx(exp_space)
            s_out = sc["singles_out"]
            s_in = sc["singles_in"]
            b_in = sc["b_in"]
            # Initialize secondary kernel verification if entering peeling subtree
            if sc["verified_r_in"] is None:
                # Find secondary_kernel in this node or a descendant leaf? Wait:
                # If peel_branch doesn't carry secondary_kernel directly, compute exact r_in directly from B_in!
                # Actually compute clean-room r_in directly here! For peel_dual we ALSO cross-check secondary_kernel!
                r_in_comp, phi_in_comp = _cr_verify_rank_and_kernel(
                    b_in, s_in, prime, base,
                    _cr_build_kernel_from_rref(b_in, s_in, prime, base),
                )
                sc["verified_r_in"] = r_in_comp
                sc["phi_in_char"] = phi_in_comp
                sc["d_in"] = len(s_in) - r_in_comp
            d_in = sc["d_in"]
            r_in = sc["verified_r_in"]
            phi_in_char = sc["phi_in_char"]

            cur_phi_in = _cr_canonical_space(nd.get("phi_in", []), d_in, prime)
            if exp_phi_in is None:
                if cur_phi_in:
                    raise VerificationError(f"Initial peel node {idx} must start with empty phi_in")
            elif cur_phi_in != exp_phi_in:
                raise VerificationError(f"Peel node {idx} phi_in mismatch")

            if kind == "peel_dual":
                if nd.get("r_in") != r_in:
                    raise VerificationError(f"peel_dual {idx} r_in={nd.get('r_in')} != {r_in}")
                if nd.get("secondary_letters") != s_in:
                    raise VerificationError(f"peel_dual {idx} secondary_letters mismatch")
                sec_ker = nd.get("secondary_kernel")
                if not isinstance(sec_ker, list):
                    raise VerificationError(f"peel_dual {idx} missing secondary_kernel")
                _, leaf_phi_in_char = _cr_verify_rank_and_kernel(b_in, s_in, prime, base, sec_ker, expected_r=r_in)
                # Ensure phi_in basis transforms are valid even if different kernel basis: verify cur_phi_in in canonical basis used!
                # Wait: since both solver and verifier use canonical pivots-with-(-row[fc]), kernels match identically;
                # assert exact kernel match so cur_phi_in coordinates correspond 1-to-1!
                expected_ker = _cr_build_kernel_from_rref(b_in, s_in, prime, base)
                if sec_ker != expected_ker:
                    raise VerificationError(f"peel_dual {idx} secondary_kernel differs from canonical kernel")

                pack_raw = nd.get("packing_occs")
                if not isinstance(pack_raw, list) or not pack_raw:
                    raise VerificationError(f"peel_dual {idx} empty packing_occs")
                pack_occs: list[tuple[str, int]] = []
                seen_pair: set[tuple[str, int]] = set()
                for item in pack_raw:
                    if not (isinstance(item, list) and len(item) == 2):
                        raise VerificationError(f"peel_dual {idx} malformed packing item")
                    b_s, p_i = item[0], item[1]
                    if b_s not in block_set or not isinstance(p_i, int) or not (0 <= p_i < len(b_s)):
                        raise VerificationError(f"peel_dual {idx} invalid occurrence in packing")
                    tup = (b_s, p_i)
                    if tup in seen_pair:
                        raise VerificationError(f"peel_dual {idx} duplicate occurrence in packing")
                    seen_pair.add(tup)
                    ch_at = b_s[p_i]
                    if ch_at not in s_out and tup not in f_out_extra:
                        raise VerificationError(
                            f"peel_dual {idx} packing occurrence ({p_i}, {ch_at!r}) is neither S_out nor in ancestor out_child path"
                        )
                    pack_occs.append(tup)
                check_no_eout_cocover(pack_occs, exp_space, s_out)
                lb = r_in + len(cur_phi_in) + len(pack_occs)
                if lb <= refutes:
                    raise VerificationError(
                        f"peel_dual {idx} bound {lb} does not exceed refutes={refutes}"
                    )

            else:  # peel_branch
                b_s = nd.get("block")
                p_i = nd.get("position")
                if b_s not in block_set or not isinstance(p_i, int) or not (0 <= p_i < len(b_s)):
                    raise VerificationError(f"peel_branch {idx} invalid (block, position)")
                in_cov, req_in_dirs = ein_covers_and_dirs(b_s, p_i, s_out, phi_in_char, cur_phi_in, d_in)
                if in_cov:
                    raise VerificationError(f"peel_branch {idx} position IS covered in E_in(space) mod phi_in")
                in_children = nd.get("in_children")
                if not isinstance(in_children, list) or not in_children:
                    raise VerificationError(f"peel_branch {idx} missing in_children")
                got_in_dirs: set[tuple[tuple[int, tuple[int, ...]], ...]] = set()
                for cidx in in_children:
                    if not isinstance(cidx, int) or not (0 <= cidx < len(nodes)):
                        raise VerificationError(f"peel_branch {idx} invalid in_child {cidx}")
                    csp_in = _cr_canonical_space(nodes[cidx].get("phi_in", []), d_in, prime)
                    got_in_dirs.add(csp_in)
                    verify_node(cidx, exp_space, 0, csp_in, f_out_extra)
                if not req_in_dirs.issubset(got_in_dirs):
                    raise VerificationError(f"peel_branch {idx} misses required secondary child subspace(s)")

                eout_has = eout_covers_any(b_s, p_i, exp_space, s_out)
                out_child = nd.get("out_child")
                if eout_has:
                    if out_child is None:
                        raise VerificationError(f"peel_branch {idx} E_out covers position, but out_child is None")
                    verify_node(out_child, exp_space, 0, cur_phi_in, f_out_extra | {(b_s, p_i)})
                else:
                    if out_child is not None:
                        raise VerificationError(f"peel_branch {idx} unexpected out_child when E_out cannot cover")
        else:
            raise VerificationError(f"Unknown node kind: {kind}")

        active.remove(idx)
        verified_states.add(state_key)

    verify_node(0, root_space, root_spare, None, frozenset())
    return {
        "valid": True,
        "rule": rule,
        "rank": rank,
        "alphabet": len(recomputed_letters),
        "nullity": d,
        "refutes": refutes,
        "certified_lower_bound": refutes + 1,
        "nodes": len(nodes),
        "visited_nodes": len(visited_nodes),
        "canonical_json_bytes": canon_bytes,
        "verify_seconds": round(time.perf_counter() - t0, 6),
    }


def _cr_build_kernel_from_rref(
    blocks: list[str],
    letters: list[str],
    prime: int,
    base: int,
) -> list[list[int]]:
    col = {c: i for i, c in enumerate(letters)}
    bvecs: list[list[int]] = []
    for b in blocks:
        if not b:
            continue
        v = [0] * len(letters)
        w = 1
        for ch in b:
            v[col[ch]] = (v[col[ch]] + w) % prime
            w = (w * base) % prime
        bvecs.append(v)
    rr = _cr_rref(bvecs, prime)
    ker: list[list[int]] = []
    for fc in range(len(letters)):
        if fc in rr:
            continue
        z = [0] * len(letters)
        z[fc] = 1
        for piv, row in rr.items():
            rv = row[fc]
            if rv:
                z[piv] = (prime - rv) % prime
        ker.append(z)
    return ker


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: verify_peel.py <programs.json> <cert_or_result.json> [--rule W2_cap160|W2_uncapped]", file=sys.stderr)
        return 2
    p_path, c_path = sys.argv[1], sys.argv[2]
    exp_rule = sys.argv[4] if len(sys.argv) >= 5 and sys.argv[3] == "--rule" else None
    with open(p_path, encoding="utf-8") as f:
        pdata = json.load(f)
    programs = pdata["programs"] if isinstance(pdata, dict) else pdata
    with open(c_path, encoding="utf-8") as f:
        cdata = json.load(f)
    cert = cdata["certificate"] if isinstance(cdata, dict) and "certificate" in cdata else cdata
    try:
        res = verify_peel_certificate(programs, cert, expected_rule=exp_rule, enforce_caps=True)
        print(json.dumps(res))
        return 0
    except VerificationError as exc:
        print(json.dumps({"valid": False, "error": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
