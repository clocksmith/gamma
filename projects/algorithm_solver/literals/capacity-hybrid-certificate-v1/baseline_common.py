#!/usr/bin/env python3
"""Shared baseline implementation used identically across all Rung 3 solver arms.

Provides:
  1. Shared preprocessing (`preprocess_corpus`): forced blocks under W2 (160-byte UTF-8 cap,
     threshold 2, no whole text), exact eligible entries E via O(N log N) bounded suffix array,
     compact block DAGs, and prime-field block rank r (best of two fields).
  2. Disjoint-position packing bound (`run_packing_bound`): greedy minimum-degree independent
     set of block positions with zero shared eligible tokens -> exact Lemma-2 0/1 integer
     potential certificate (`bits-potential-certificate/v1`).
  3. Shortest-path Lagrangian relaxation (`run_lagrangian_dual`): Canzar et al. (2012)
     Held-Karp / Polyak subgradient ascent over all of E (or any restricted subset P for
     hybrid L0 / L1 leaves) -> exact integer potentials verified by Lemma 2 (sorted charges
     S_T < Pi) + greedy-pruned primal dictionary.
  4. Dictionary replay & greedy pruning (`spells_block`, `prune_dictionary`).

Zero solver shortcuts: every certified lower bound is backed by exact integer potentials
(or block rank), and every certified upper bound is backed by a legal replayed dictionary.
"""
from __future__ import annotations

from collections import defaultdict
import time
from typing import Any

FIELDS: tuple[tuple[int, int], ...] = ((1_000_000_007, 2), (998_244_353, 3))
CAP = 160


def forced_blocks_w2(programs: list[str]) -> list[str]:
    owners: dict[str, set[int]] = {}
    for pidx, text in enumerate(programs):
        for i in range(len(text) - 1):
            owners.setdefault(text[i : i + 2], set()).add(pidx)
    blocks: set[str] = set()
    for text in programs:
        start = 0
        for i in range(len(text) - 1):
            if len(owners[text[i : i + 2]]) < 2:
                blocks.add(text[start : i + 1])
                start = i + 1
        blocks.add(text[start:])
    return sorted(blocks)


def suffix_shared_lengths_w2(programs: list[str], cap: int = CAP) -> list[list[int]]:
    items: list[tuple[str, int, int]] = []
    for pidx, s in enumerate(programs):
        for i in range(len(s)):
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
        v = [(x * inv) % prime for x in v]
        for other, row in list(basis.items()):
            if row[pivot]:
                f = row[pivot]
                basis[other] = [(a - f * b) % prime for a, b in zip(row, v)]
        basis[pivot] = v
    return basis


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


def dictionary_spells_blocks(blocks: list[str], dictionary: list[str]) -> bool:
    by_first: dict[str, list[str]] = defaultdict(list)
    for tok in dictionary:
        by_first[tok[0]].append(tok)
    return all(spells_text(b, by_first) for b in blocks)


def prune_dictionary(blocks: list[str], dictionary: list[str]) -> list[str]:
    """Deterministic greedy pruning of redundant entries while preserving exact spelling of all blocks."""
    current = list(dict.fromkeys(dictionary))
    # Try dropping longer entries first (or rare singletons), keeping minimal spelling set
    for tok in sorted(current, key=lambda x: (len(x) > 1, -len(x), x)):
        rest = [d for d in current if d != tok]
        if rest and dictionary_spells_blocks(blocks, rest):
            current = rest
    return current


def preprocess_corpus(programs: list[str], *, cap: int = CAP) -> dict[str, Any]:
    """Shared deterministic preprocessing identical across all three Rung 3 solver arms."""
    t0 = time.perf_counter()
    whole = set(programs)
    letters = sorted(set("".join(programs)))
    col = {c: i for i, c in enumerate(letters)}
    blocks = forced_blocks_w2(programs)

    # Best prime-field block rank across the two fixed fields
    def block_vecs(prime: int, base: int) -> list[list[int]]:
        out = []
        for b in blocks:
            v = [0] * len(letters)
            w = 1
            for ch in b:
                v[col[ch]] = (v[col[ch]] + w) % prime
                w = (w * base) % prime
            out.append(v)
        return out

    best = None
    for prime, base in FIELDS:
        rows = reduced_rows(block_vecs(prime, base), prime)
        if best is None or len(rows) > len(best[2]):
            best = (prime, base, rows)
    assert best is not None
    prime, base, rows = best
    rank = len(rows)
    nullity = len(letters) - rank
    all_singletons_eligible = all(c not in whole for c in letters)
    singleton_dict = list(letters) if all_singletons_eligible else None

    # Fast path: when r == |Sigma| (saturated) and all singletons are eligible, OPT == |Sigma|
    # is already certified by block rank alone; no DAG / eligible-substring build is needed!
    if nullity == 0 and all_singletons_eligible:
        return {
            "programs": programs,
            "whole": whole,
            "letters": letters,
            "alphabet": len(letters),
            "column": col,
            "blocks": blocks,
            "prime": prime,
            "base": base,
            "rref_rows": rows,
            "rank": rank,
            "nullity": 0,
            "saturated": True,
            "tok_to_id": {},
            "id_to_tok": [],
            "block_dags": [],
            "arc_tid": [],
            "tok_arcs": [],
            "arc_meta": [],
            "num_tokens": 0,
            "num_arcs": 0,
            "all_singletons_eligible": True,
            "singleton_dict": singleton_dict,
            "preprocess_seconds": round(time.perf_counter() - t0, 6),
        }

    # Exact eligible multi-char tokens via bounded suffix array
    wit = suffix_shared_lengths_w2(programs, cap=cap)
    elig_multi: set[str] = set()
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
                if b_bytes > cap:
                    break
                sub = s[i:j]
                if sub not in whole:
                    elig_multi.add(sub)

    max_len_by_first: dict[str, int] = {}
    for tok in elig_multi:
        ch0 = tok[0]
        tl = len(tok)
        if tl > max_len_by_first.get(ch0, 0):
            max_len_by_first[ch0] = tl

    # Build compact integer-indexed DAGs over deduplicated forced blocks in O(sum(|b|) * cap)
    tok_to_id: dict[str, int] = {}
    id_to_tok: list[str] = []
    block_dags: list[list[list[tuple[int, int, int]]]] = []
    arc_tid: list[int] = []
    tok_arcs: list[list[int]] = []
    arc_meta: list[tuple[int, int, int, int]] = []  # (bi, i, j, tid)

    def get_tid(tok: str) -> int:
        tid = tok_to_id.get(tok)
        if tid is None:
            tid = len(id_to_tok)
            tok_to_id[tok] = tid
            id_to_tok.append(tok)
            tok_arcs.append([])
        return tid

    for bi, b in enumerate(blocks):
        n = len(b)
        adj: list[list[tuple[int, int, int]]] = [[] for _ in range(n)]
        for i in range(n):
            ch = b[i]
            if ch not in whole:
                tid = get_tid(ch)
                aid = len(arc_tid)
                arc_tid.append(tid)
                tok_arcs[tid].append(aid)
                arc_meta.append((bi, i, i + 1, tid))
                adj[i].append((aid, i + 1, tid))
            max_l = max_len_by_first.get(ch, 0)
            if max_l >= 2:
                hi = min(n, i + max_l)
                for j in range(i + 2, hi + 1):
                    sub = b[i:j]
                    if sub in elig_multi:
                        tid = get_tid(sub)
                        aid = len(arc_tid)
                        arc_tid.append(tid)
                        tok_arcs[tid].append(aid)
                        arc_meta.append((bi, i, j, tid))
                        adj[i].append((aid, j, tid))
        block_dags.append(adj)

    return {
        "programs": programs,
        "whole": whole,
        "letters": letters,
        "alphabet": len(letters),
        "column": col,
        "blocks": blocks,
        "prime": prime,
        "base": base,
        "rref_rows": rows,
        "rank": rank,
        "nullity": nullity,
        "saturated": nullity == 0,
        "tok_to_id": tok_to_id,
        "id_to_tok": id_to_tok,
        "block_dags": block_dags,
        "arc_tid": arc_tid,
        "tok_arcs": tok_arcs,
        "arc_meta": arc_meta,
        "num_tokens": len(id_to_tok),
        "num_arcs": len(arc_tid),
        "all_singletons_eligible": all_singletons_eligible,
        "singleton_dict": singleton_dict,
        "preprocess_seconds": round(time.perf_counter() - t0, 6),
    }


def lemma2_bound_from_potentials(
    blocks: list[str],
    block_dags: list[list[list[tuple[int, int, int]]]],
    num_tokens: int,
    potentials_list: list[list[int]],
    allowed_tids: set[int] | None = None,
) -> tuple[int, int, dict[str, list[int]]]:
    """Given exact integer potentials per block, compute the exact strongest Lemma-2 lower bound
    (largest T + 1 such that S_T < Pi) over `allowed_tids` (or all tokens if None).

    Returns (certified_lower_bound, total_pi, sparse_potentials_dict).
    """
    total_pi = 0
    charges = [0] * num_tokens
    sparse_pots: dict[str, list[int]] = {}
    for bi, adj in enumerate(block_dags):
        pi = potentials_list[bi]
        delta_b = pi[-1] - pi[0]
        if delta_b == 0 and all(v == pi[0] for v in pi):
            continue
        total_pi += delta_b
        sparse_pots[blocks[bi]] = pi
        for i, edges in enumerate(adj):
            pi_i = pi[i]
            for _aid, j, tid in edges:
                if allowed_tids is not None and tid not in allowed_tids:
                    continue
                diff = pi[j] - pi_i
                if diff > 0:
                    charges[tid] += diff

    if total_pi <= 0:
        return 0, total_pi, {}

    pos = sorted((c for c in charges if c > 0), reverse=True)
    # Largest T such that sum(pos[:T]) < total_pi => certified lower bound is T + 1
    acc = 0
    refuted_t = 0
    for c in pos:
        if acc + c < total_pi:
            acc += c
            refuted_t += 1
        else:
            break
    else:
        # Even ALL positive charges sum to < total_pi -> infeasible for ANY finite T!
        return num_tokens + 1, total_pi, sparse_pots

    return refuted_t + 1, total_pi, sparse_pots


def run_packing_bound(pre: dict[str, Any]) -> dict[str, Any]:
    """Disjoint-position packing witness emitted as an exact Lemma-2 0/1 potential certificate.

    Every packed block position (bi, pos) has a set of eligible tokens covering it; greedy
    minimum-degree selection ensures no eligible token covers two packed positions. Setting
    pi_b[k] = count of packed positions in block b strictly before k yields Pi = |packed|
    and max token charge c_t <= 1, certifying OPT >= |packed| under Lemma 2.
    """
    t0 = time.perf_counter()
    blocks = pre["blocks"]
    block_dags = pre["block_dags"]
    num_tokens = pre["num_tokens"]

    # Map each block position (bi, pos) to the set of token IDs whose arcs cover pos
    pos_tokens: list[tuple[int, int, set[int]]] = []
    for bi, adj in enumerate(block_dags):
        n = len(adj)
        cov: list[set[int]] = [set() for _ in range(n)]
        for i, edges in enumerate(adj):
            for _aid, j, tid in edges:
                for p in range(i, j):
                    cov[p].add(tid)
        for p in range(n):
            pos_tokens.append((bi, p, cov[p]))

    # Greedy minimum-degree independent set over token-sharing hypergraph
    pos_tokens.sort(key=lambda item: (len(item[2]), item[0], item[1]))
    used_tids: set[int] = set()
    packed: list[tuple[int, int]] = []
    for bi, p, tids in pos_tokens:
        if not tids:
            # Uncoverable position -> unspellable corpus!
            continue
        if tids.isdisjoint(used_tids):
            packed.append((bi, p))
            used_tids |= tids

    packed_by_block: dict[int, set[int]] = defaultdict(set)
    for bi, p in packed:
        packed_by_block[bi].add(p)

    pots_list: list[list[int]] = []
    for bi, b in enumerate(blocks):
        ps = packed_by_block.get(bi)
        if not ps:
            pots_list.append([0] * (len(b) + 1))
        else:
            row = [0] * (len(b) + 1)
            acc = 0
            for idx in range(len(b)):
                if idx in ps:
                    acc += 1
                row[idx + 1] = acc
            pots_list.append(row)

    lb, total_pi, sparse_pots = lemma2_bound_from_potentials(blocks, block_dags, num_tokens, pots_list)
    cert = None
    if lb > 0:
        cert = {
            "schema": "bits-potential-certificate/v1",
            "rule": "W2",
            "source": "disjoint-position-packing",
            "refutes": lb - 1,
            "lowerBound": lb,
            "potentials": sparse_pots,
        }
    return {
        "certified_lower_bound": lb,
        "packed_positions": len(packed),
        "total_pi": total_pi,
        "certificate": cert,
        "elapsed_seconds": round(time.perf_counter() - t0, 6),
    }


def _project_simplex_le_one(vals: list[float]) -> list[float]:
    pos = [v if v > 0.0 else 0.0 for v in vals]
    s = sum(pos)
    if s <= 1.0:
        return pos
    u = sorted(pos, reverse=True)
    cssv = 0.0
    theta = 0.0
    for j, uj in enumerate(u):
        cssv += uj
        t = (cssv - 1.0) / (j + 1)
        if uj - t > 0.0:
            theta = t
    return [v - theta if v > theta else 0.0 for v in pos]


def _integer_potentials_from_lam(
    block_dags: list[list[list[tuple[int, int, int]]]],
    lam: list[float],
    allowed_tids: set[int] | None,
    scale: int = 1_000_000,
) -> tuple[bool, list[list[int]]]:
    """Compute exact integer topological DAG shortest-path potentials on every block.
    Returns (all_blocks_reachable, potentials_list). If any block is unreachable under
    `allowed_tids`, returns (False, [])."""
    int_lam = [max(0, int(round(v * scale))) for v in lam]
    INF = 10**30
    pots_list: list[list[int]] = []
    for adj in block_dags:
        n = len(adj)
        dist = [INF] * (n + 1)
        dist[0] = 0
        for i in range(n):
            di = dist[i]
            if di == INF:
                continue
            for aid, j, tid in adj[i]:
                if allowed_tids is not None and tid not in allowed_tids:
                    continue
                cand = di + int_lam[aid]
                if cand < dist[j]:
                    dist[j] = cand
        if dist[n] == INF:
            return False, []
        # Replace any unreachable intermediate nodes with 0 (safe for Lemma 2 since unreachable
        # vertices never appear on any valid parse, or clamp monotonically)
        last_ok = 0
        for idx in range(n + 1):
            if dist[idx] == INF:
                dist[idx] = last_ok
            else:
                last_ok = dist[idx]
        pots_list.append(dist)
    return True, pots_list


def run_lagrangian_dual(
    pre: dict[str, Any],
    *,
    allowed_tids: set[int] | None = None,
    target_refute_t: int | None = None,
    time_budget_s: float = 10.0,
    max_iters: int = 300,
    extract_primal: bool = True,
    initial_lam: list[float] | None = None,
) -> dict[str, Any]:
    """Shortest-path Lagrangian relaxation over `allowed_tids` (or all E if None).

    Returns exact integer potentials verified by Lemma 2 (sorted charges S_T < Pi),
    optional early-exit once `certified_lower_bound > target_refute_t` (or a block is
    unparseable by `allowed_tids`), optional greedy-pruned primal dictionary, and
    `best_lam` for warm-starting Stage 3 refinement without discarding progress.
    """
    t0 = time.perf_counter()
    blocks = pre["blocks"]
    block_dags = pre["block_dags"]
    id_to_tok = pre["id_to_tok"]
    tok_arcs = pre["tok_arcs"]
    num_t = pre["num_tokens"]
    num_a = pre["num_arcs"]

    # Build filtered per-token arc lists once for restricted P (L0 / L1 leaves)
    if allowed_tids is None:
        active_tok_arcs = tok_arcs
    else:
        active_tok_arcs = [tok_arcs[tid] if tid in allowed_tids else [] for tid in range(num_t)]

    # Initialize multipliers: warm start if provided, else pinned len-1 blocks = 1.0, others uniform
    pinned: set[int] = set()
    for bi, b in enumerate(blocks):
        if len(b) == 1:
            edges = [e for e in block_dags[bi][0] if allowed_tids is None or e[2] in allowed_tids]
            if not edges:
                return {
                    "unparseable": True,
                    "certified_lower_bound": num_t + 1,
                    "potentials": None,
                    "dictionary": None,
                    "iterations": 0,
                    "elapsed_seconds": round(time.perf_counter() - t0, 6),
                }
            if len(edges) == 1:
                pinned.add(edges[0][2])

    if initial_lam is not None and len(initial_lam) == num_a:
        lam = list(initial_lam)
    else:
        lam = [0.0] * num_a
        for bi, b in enumerate(blocks):
            if len(b) == 1:
                edges = [e for e in block_dags[bi][0] if allowed_tids is None or e[2] in allowed_tids]
                if len(edges) == 1:
                    lam[edges[0][0]] = 1.0
        for tid, aids in enumerate(active_tok_arcs):
            if tid in pinned or not aids:
                continue
            w = 1.0 / len(aids)
            for aid in aids:
                lam[aid] = w

    best_lb_float = -1.0
    best_lam = list(lam)
    best_cert_lb = 0
    best_sparse_pots: dict[str, list[int]] = {}
    best_dict: list[str] | None = (
        list(pre["singleton_dict"]) if (extract_primal and allowed_tids is None and pre["singleton_dict"] is not None) else None
    )
    best_ub = len(best_dict) if best_dict is not None else num_t

    gamma = 2.0
    stall = 0
    INF = 1e30
    iters_done = 0

    for it in range(1, max_iters + 1):
        if time.perf_counter() - t0 >= time_budget_s:
            break
        iters_done = it

        dual_val = 0.0
        used_arcs: list[int] = []
        used_tids: set[int] = set()
        for adj in block_dags:
            n = len(adj)
            dist = [INF] * (n + 1)
            par_node = [-1] * (n + 1)
            par_arc = [-1] * (n + 1)
            par_tid = [-1] * (n + 1)
            dist[0] = 0.0
            for i in range(n):
                di = dist[i]
                if di >= INF:
                    continue
                for aid, j, tid in adj[i]:
                    if allowed_tids is not None and tid not in allowed_tids:
                        continue
                    cand = di + lam[aid]
                    if cand < dist[j]:
                        dist[j] = cand
                        par_node[j] = i
                        par_arc[j] = aid
                        par_tid[j] = tid
            if dist[n] >= INF:
                return {
                    "unparseable": True,
                    "certified_lower_bound": num_t + 1,
                    "potentials": None,
                    "dictionary": None,
                    "iterations": it,
                    "elapsed_seconds": round(time.perf_counter() - t0, 6),
                }
            dual_val += dist[n]
            cur = n
            while cur > 0:
                used_arcs.append(par_arc[cur])
                used_tids.add(par_tid[cur])
                cur = par_node[cur]

        if dual_val > best_lb_float + 1e-9:
            best_lb_float = dual_val
            best_lam = list(lam)
            stall = 0
            # Fast early exit if target_refute_t is already exceeded
            if target_refute_t is not None and dual_val > target_refute_t + 1e-4:
                ok_reach, pots_list = _integer_potentials_from_lam(block_dags, best_lam, allowed_tids)
                if not ok_reach:
                    return {
                        "unparseable": True,
                        "certified_lower_bound": num_t + 1,
                        "potentials": None,
                        "dictionary": None,
                        "iterations": it,
                        "elapsed_seconds": round(time.perf_counter() - t0, 6),
                    }
                lb_now, _, sparse_now = lemma2_bound_from_potentials(blocks, block_dags, num_t, pots_list, allowed_tids)
                if lb_now > best_cert_lb:
                    best_cert_lb = lb_now
                    best_sparse_pots = sparse_now
                if best_cert_lb > target_refute_t:
                    break
        else:
            stall += 1
            if stall >= 15:
                gamma *= 0.5
                stall = 0
                if gamma < 1e-4:
                    break

        # Periodic primal extraction (only when extract_primal=True and promising)
        if extract_primal and len(used_tids) < best_ub:
            cand_dict = [id_to_tok[tid] for tid in sorted(used_tids)]
            if len(cand_dict) < best_ub:
                pruned = prune_dictionary(blocks, cand_dict)
                if len(pruned) < best_ub:
                    best_ub = len(pruned)
                    best_dict = pruned
                    if target_refute_t is not None and best_ub <= target_refute_t:
                        break

        # Held-Karp / Polyak subgradient step: subgradient g_a = 1 if a in shortest path else 0
        # For each token t used in shortest paths, push multipliers onto used occurrences and project
        used_set = set(used_arcs)
        target_ub = max(float(best_ub), dual_val + 1.0)
        grad_sq = float(len(used_set))
        if grad_sq <= 0.0:
            break
        step = gamma * (target_ub - dual_val) / grad_sq
        touched_tids: set[int] = set(used_tids)
        for tid in touched_tids:
            if tid in pinned:
                continue
            aids = active_tok_arcs[tid]
            if not aids:
                continue
            vals = [lam[aid] + (step if aid in used_set else 0.0) for aid in aids]
            proj = _project_simplex_le_one(vals)
            for aid, pv in zip(aids, proj):
                lam[aid] = pv

    # Final exact integer Lemma-2 verification on best_lam
    ok_reach, pots_list = _integer_potentials_from_lam(block_dags, best_lam, allowed_tids)
    if not ok_reach:
        return {
            "unparseable": True,
            "certified_lower_bound": num_t + 1,
            "potentials": None,
            "dictionary": best_dict,
            "iterations": iters_done,
            "elapsed_seconds": round(time.perf_counter() - t0, 6),
        }
    lb_final, total_pi, sparse_final = lemma2_bound_from_potentials(blocks, block_dags, num_t, pots_list, allowed_tids)
    if lb_final >= best_cert_lb:
        best_cert_lb = lb_final
        best_sparse_pots = sparse_final

    cert = None
    if allowed_tids is None and best_cert_lb > 0:
        cert = {
            "schema": "bits-potential-certificate/v1",
            "rule": "W2",
            "source": "lagrangian-dual",
            "refutes": best_cert_lb - 1,
            "lowerBound": best_cert_lb,
            "potentials": best_sparse_pots,
        }

    return {
        "unparseable": False,
        "certified_lower_bound": best_cert_lb,
        "float_dual_bound": round(best_lb_float, 6),
        "potentials": best_sparse_pots,
        "certificate": cert,
        "dictionary": best_dict,
        "best_lam": best_lam if allowed_tids is None else None,
        "iterations": iters_done,
        "elapsed_seconds": round(time.perf_counter() - t0, 6),
    }
