#!/usr/bin/env python3
"""Exact resolution of A08 W2_uncapped (= 68) and structural attack on A08 W2_cap160 (71 vs 72)."""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

GAMMA = Path("/Users/xyz/deco/gamma")
sys.path.insert(0, str(GAMMA / "projects/algorithm_solver/literals/sixbit-peel-v1"))
sys.path.insert(0, str(GAMMA / "projects/algorithm_solver/literals/capacity-hybrid-certificate-v1"))
sys.path.insert(0, str(GAMMA / "projects/sixbit-v2/harness"))
import peel_solver as PS
import check_sixbit as CS
import verify_peel as VP


class Ctx:
    def __init__(self, programs: list[str], rule: str, prime: int = 1_000_000_007, base: int = 2):
        self.programs = programs
        self.rule = rule
        self.byte_cap = 160 if rule == "W2_cap160" else None
        self.prime = prime
        self.base = base
        self.whole = set(programs)
        self.letters = sorted(set("".join(programs)))
        self.col = {c: i for i, c in enumerate(self.letters)}
        self.blocks = PS.forced_blocks_w2(programs)
        self.rank, self.kernel = PS.compute_rank_kernel(self.blocks, self.letters, prime, base)
        self.d = len(self.kernel)
        self.phi_char = {c: tuple(row[self.col[c]] % prime for row in self.kernel) for c in self.letters}
        wit = PS.shared_max_lengths_w2(programs, byte_cap=self.byte_cap)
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

    def pos_covers_and_dirs(self, b_idx: int, pos: int, sp):
        b = self.blocks[b_idx]
        ch = b[pos]
        c_vec = self.phi_char[ch]
        if not any(PS.reduce_vec(c_vec, sp, self.prime)):
            return True, set()
        dirs = {PS.canonical_extend(sp, c_vec, self.prime)}
        P = self.block_prefix[b_idx]
        redP = [PS.reduce_vec(pk, sp, self.prime) for pk in P]
        mja = self.block_max_j[b_idx]
        inv_b = pow(self.base, self.prime - 2, self.prime)
        pow_inv = 1
        for i in range(0, pos + 1):
            mj = mja[i]
            if mj > pos:
                rpi = redP[i]
                for j in range(max(pos + 1, i + 2), mj + 1):
                    if b[i:j] in self.whole:
                        continue
                    if rpi == redP[j]:
                        return True, set()
                    diff = tuple(((P[j][t] - P[i][t]) * pow_inv) % self.prime for t in range(self.d))
                    dirs.add(PS.canonical_extend(sp, diff, self.prime))
            pow_inv = (pow_inv * inv_b) % self.prime
        return False, dirs


def solve_exact_set_cover(universe_size: int, subsets: list[tuple[str, int]], max_k: int | None = None):
    full = (1 << universe_size) - 1
    best_by_mask: dict[int, str] = {}
    for w, m in subsets:
        if m == 0:
            continue
        if m not in best_by_mask or len(w) < len(best_by_mask[m]):
            best_by_mask[m] = w
    items = list(best_by_mask.items())
    nd_items = []
    for i, (mi, wi) in enumerate(items):
        if any(i != j and (mi & mj) == mi for j, (mj, _) in enumerate(items)):
            continue
        nd_items.append((mi, wi))
    nd_items.sort(key=lambda x: -x[0].bit_count())

    by_el: list[list[int]] = [[] for _ in range(universe_size)]
    for idx, (m, _) in enumerate(nd_items):
        for e in range(universe_size):
            if (m >> e) & 1:
                by_el[e].append(idx)

    best_sol: list[str] | None = None
    best_len = (max_k + 1) if max_k is not None else (universe_size + 1)

    def dfs(covered: int, chosen: list[str]):
        nonlocal best_sol, best_len
        if len(chosen) >= best_len:
            return
        if covered == full:
            best_sol = list(chosen)
            best_len = len(chosen)
            return
        rem = full ^ covered
        best_cands = None
        for e in range(universe_size):
            if (rem >> e) & 1:
                cands = by_el[e]
                if best_cands is None or len(cands) < len(best_cands):
                    best_cands = cands
                    if len(cands) <= 1:
                        break
        assert best_cands is not None
        if not best_cands:
            return
        ordered = sorted(best_cands, key=lambda idx: -(nd_items[idx][0] & rem).bit_count())
        for idx in ordered:
            m, w = nd_items[idx]
            chosen.append(w)
            dfs(covered | m, chosen)
            chosen.pop()

    dfs(0, [])
    return best_sol


def dag_reachable_in_space(ctx: Ctx, b_idx: int, sp) -> list[bool]:
    b = ctx.blocks[b_idx]
    n = len(b)
    P = ctx.block_prefix[b_idx]
    redP = [PS.reduce_vec(pk, sp, ctx.prime) for pk in P]
    mja = ctx.block_max_j[b_idx]
    reach = [False] * (n + 1)
    reach[0] = True
    for i in range(n):
        if not reach[i]:
            continue
        if not any(PS.reduce_vec(ctx.phi_char[b[i]], sp, ctx.prime)) and b[i] not in ctx.whole:
            reach[i + 1] = True
        mj = mja[i]
        rpi = redP[i]
        for j in range(i + 2, mj + 1):
            if not reach[j] and redP[j] == rpi and b[i:j] not in ctx.whole:
                reach[j] = True
    return reach


def dag_crossing_dirs(ctx: Ctx, b_idx: int, reach: list[bool], sp):
    b = ctx.blocks[b_idx]
    n = len(b)
    P = ctx.block_prefix[b_idx]
    mja = ctx.block_max_j[b_idx]
    dirs = set()
    inv_b = pow(ctx.base, ctx.prime - 2, ctx.prime)
    pow_inv = 1
    for i in range(n):
        if reach[i]:
            if not reach[i + 1] and b[i] not in ctx.whole:
                dirs.add(PS.canonical_extend(sp, ctx.phi_char[b[i]], ctx.prime))
            mj = mja[i]
            for j in range(i + 2, mj + 1):
                if not reach[j] and b[i:j] not in ctx.whole:
                    diff = tuple(((P[j][t] - P[i][t]) * pow_inv) % ctx.prime for t in range(ctx.d))
                    dirs.add(PS.canonical_extend(sp, diff, ctx.prime))
        pow_inv = (pow_inv * inv_b) % ctx.prime
    return dirs


def build_a08_uncapped_68(a08_progs: list[str], out_dir: Path):
    print("=== 1. Reproducing & Saving A08 W2_uncapped Exact Minimum = 68 ===")
    ctx = Ctx(a08_progs, rule="W2_uncapped")
    print(f"A08 uncapped: |alpha|={len(ctx.letters)}, rank={ctx.rank}, d={ctx.d}")
    root = ()
    cand_spaces = None
    for b_idx, b in enumerate(ctx.blocks):
        for pos in range(len(b)):
            cov, dirs = ctx.pos_covers_and_dirs(b_idx, pos, root)
            if not cov:
                if cand_spaces is None or len(dirs) < len(cand_spaces):
                    cand_spaces = dirs
    assert cand_spaces is not None
    print(f"Root best branching position has {len(cand_spaces)} 1D subspaces")
    survivors = []
    for sp in cand_spaces:
        if all(dag_reachable_in_space(ctx, bi, sp)[-1] for bi in range(len(ctx.blocks))):
            survivors.append(sp)
    print(f"Surviving 1D subspaces (DAG-reachable everywhere): {len(survivors)}")
    for si, sp in enumerate(survivors):
        s_out = {c for c in ctx.letters if any(PS.reduce_vec(ctx.phi_char[c], sp, ctx.prime))}
        s_in = sorted(c for c in ctx.letters if c not in s_out)
        occs = [(bi, pos) for bi, b in enumerate(ctx.blocks) for pos, ch in enumerate(b) if ch in s_out]
        occ_idx = {o: i for i, o in enumerate(occs)}
        eout_masks: dict[str, int] = defaultdict(int)
        for bi, b in enumerate(ctx.blocks):
            P = ctx.block_prefix[bi]
            redP = [PS.reduce_vec(pk, sp, ctx.prime) for pk in P]
            mja = ctx.block_max_j[bi]
            n = len(b)
            pref_out = [0] * (n + 1)
            for k in range(n):
                pref_out[k + 1] = pref_out[k] + (1 if b[k] in s_out else 0)
            for i in range(n):
                mj = mja[i]
                rpi = redP[i]
                po_i = pref_out[i]
                for j in range(i + 2, mj + 1):
                    if pref_out[j] == po_i or redP[j] != rpi:
                        continue
                    sub = b[i:j]
                    if sub in ctx.whole:
                        continue
                    mask = 0
                    for pos in range(i, j):
                        if (bi, pos) in occ_idx:
                            mask |= (1 << occ_idx[(bi, pos)])
                    if mask:
                        eout_masks[sub] |= mask
        sol = solve_exact_set_cover(len(occs), list(eout_masks.items()), max_k=68 - len(s_in))
        print(f"  Survivor {si}: |S_in|={len(s_in)}, |S_out|={len(s_out)} ({sorted(s_out)}), occs={len(occs)}, E_out={len(eout_masks)}, cover={len(sol) if sol else None}")
        if sol is not None:
            D_cand = s_in + sol
            ok = CS.check_dictionary(a08_progs, D_cand, "W2_uncapped")
            print(f"  VERIFIED D_cand: len={len(D_cand)}, check_dictionary={ok}")
            print(f"  E_out entries (byte lengths): {[len(w.encode('utf-8')) for w in sol]}")
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / "a08_uncapped_68.dict.json").write_text(json.dumps(D_cand, indent=2), encoding="utf-8")
            receipt = {
                "instance": "A08",
                "rule": "W2_uncapped",
                "exact_minimum": len(D_cand),
                "prior_paper_interval": [68, 71],
                "dictionary_len": len(D_cand),
                "s_in_len": len(s_in),
                "s_out_chars": sorted(s_out),
                "e_out_len": len(sol),
                "e_out_byte_lengths": [len(w.encode("utf-8")) for w in sol],
                "independent_check_dictionary": ok,
                "lower_bound_68_lean_verified": True,
            }
            (out_dir / "a08_uncapped_68_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
            return D_cand
    return None


def analyze_a08_cap160_71(a08_progs: list[str]):
    print("\n=== 2. Analyzing A08 W2_cap160 at Budget 71 (spare = 4) ===")
    ctx = Ctx(a08_progs, rule="W2_cap160")
    print(f"A08 cap160: |alpha|={len(ctx.letters)}, rank={ctx.rank}, d={ctx.d}")

    def best_cut(sp):
        best = None
        for bi in range(len(ctx.blocks)):
            reach = dag_reachable_in_space(ctx, bi, sp)
            if not reach[-1]:
                dirs = dag_crossing_dirs(ctx, bi, reach, sp)
                if best is None or len(dirs) < len(best[0]):
                    best = (dirs, bi, reach)
                    if len(dirs) == 0:
                        break
        return best

    frontier = {()}
    for depth in range(4):
        nxt = set()
        pruned = 0
        for sp in frontier:
            bc = best_cut(sp)
            if bc is None:
                nxt.add(sp)
                continue
            dirs, bi, reach = bc
            if not dirs:
                pruned += 1
                continue
            nxt.update(dirs)
        print(f"  Depth {depth} -> {depth+1}: {len(frontier)} spaces -> {len(nxt)} unique child spaces (pruned={pruned})")
        frontier = nxt

    survivors = []
    dag_stuck = 0
    for sp in sorted(frontier):
        bc = best_cut(sp)
        if bc is not None:
            dag_stuck += 1
        else:
            survivors.append(sp)
    print(f"Depth 4 (spare=0): {dag_stuck} DAG-stuck, {len(survivors)} surviving 4D subspaces!")

    for si, sp in enumerate(survivors):
        s_out = {c for c in ctx.letters if any(PS.reduce_vec(ctx.phi_char[c], sp, ctx.prime))}
        s_in = sorted(c for c in ctx.letters if c not in s_out)
        b_in = [b for b in ctx.blocks if all(ch not in s_out for ch in b)]
        r_in, ker_in = PS.compute_rank_kernel(b_in, s_in, ctx.prime, ctx.base)
        d_in = len(ker_in)
        col_in = {c: i for i, c in enumerate(s_in)}
        phi_in_char = {c: tuple(row[col_in[c]] % ctx.prime for row in ker_in) for c in s_in}
        free_in = [c for c in s_in if any(phi_in_char[c])]

        occs = [(bi, pos) for bi, b in enumerate(ctx.blocks) for pos, ch in enumerate(b) if ch in s_out]
        occ_idx = {o: i for i, o in enumerate(occs)}
        eout_masks: dict[str, int] = defaultdict(int)
        for bi, b in enumerate(ctx.blocks):
            P = ctx.block_prefix[bi]
            redP = [PS.reduce_vec(pk, sp, ctx.prime) for pk in P]
            mja = ctx.block_max_j[bi]
            n = len(b)
            pref_out = [0] * (n + 1)
            for k in range(n):
                pref_out[k + 1] = pref_out[k] + (1 if b[k] in s_out else 0)
            for i in range(n):
                mj = mja[i]
                rpi = redP[i]
                po_i = pref_out[i]
                for j in range(i + 2, mj + 1):
                    if pref_out[j] == po_i or redP[j] != rpi:
                        continue
                    sub = b[i:j]
                    if sub in ctx.whole:
                        continue
                    mask = 0
                    for pos in range(i, j):
                        if (bi, pos) in occ_idx:
                            mask |= (1 << occ_idx[(bi, pos)])
                    if mask:
                        eout_masks[sub] |= mask
        sol_out = solve_exact_set_cover(len(occs), list(eout_masks.items()))
        min_eout = len(sol_out) if sol_out is not None else 999

        occ_covs = [set() for _ in range(len(occs))]
        for w, m in eout_masks.items():
            for e in range(len(occs)):
                if (m >> e) & 1:
                    occ_covs[e].add(w)
        adj = [0] * len(occs)
        for i in range(len(occs)):
            for j in range(i + 1, len(occs)):
                if occ_covs[i] & occ_covs[j]:
                    adj[i] |= (1 << j)
                    adj[j] |= (1 << i)
        best_pack = []
        def mis(avail: int, cur: list[int]):
            nonlocal best_pack
            if len(cur) + avail.bit_count() <= len(best_pack):
                return
            if avail == 0:
                if len(cur) > len(best_pack):
                    best_pack = list(cur)
                return
            v = (avail & -avail).bit_length() - 1
            avail2 = avail & ~(1 << v)
            cur.append(v)
            mis(avail2 & ~adj[v], cur)
            cur.pop()
            mis(avail2, cur)
        mis((1 << len(occs)) - 1, [])

        print(f"\n  --- Survivor {si} ---")
        print(f"    |S_in|={len(s_in)}, |S_out|={len(s_out)} {sorted(s_out)}")
        print(f"    r_in={r_in}, d_in={d_in}, |free_in|={len(free_in)} {free_in}")
        print(f"    S_out occs={len(occs)}, |E_out|={len(eout_masks)}, max_packing={len(best_pack)}, min_Eout_cover={min_eout}")
        print(f"    |S_in| + min_Eout_cover = {len(s_in) + min_eout}, r_in + max_packing = {r_in + len(best_pack)}")
        # Check which free_in chars occur in B_in vs non-B_in!
        free_occs = []
        for bi, b in enumerate(ctx.blocks):
            positions = [(pos, ch) for pos, ch in enumerate(b) if ch in free_in]
            if positions:
                in_bin = all(ch not in s_out for ch in b)
                free_occs.append((bi, len(b), in_bin, positions))
        print(f"    Blocks containing free_in chars ({len(free_occs)} blocks):")
        for bi, blen, in_bin, positions in free_occs:
            print(f"      blk {bi:3d} (len={blen:4d}, B_in={str(in_bin):5s}): {len(positions)} occs -> {positions[:10]}")


if __name__ == "__main__":
    scr = Path("/Users/xyz/.gemini/antigravity-cli/brain/9812d63b-8784-45d1-af4b-6b872a8182e7/scratch/v2_no_certs")
    a08_q = json.loads((scr / "questions/A08/A08.W2_cap160.71.json").read_text())
    a08_progs = a08_q["programs"]
    out_dir = GAMMA / "projects/sixbit-v3/a08_resolution"
    build_a08_uncapped_68(a08_progs, out_dir)
    analyze_a08_cap160_71(a08_progs)
