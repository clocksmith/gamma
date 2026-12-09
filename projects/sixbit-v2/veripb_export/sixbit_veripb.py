#!/usr/bin/env python3
"""Translate Six-Bit rank and defect-tree certificates into VeriPB 3.0 proofs.

The translator writes two files for one budget question (files, K):

* an OPB formula that says "some eligible dictionary of at most K entries spells every forced block"
  (per-block path-flow encoding; see encode_opb), and
* a cutting-planes proof (pol and red steps only) that derives contradiction from that formula,
  following the certificate's field parameters, kernel, branch positions and child spaces.

The translator does not decide whether the certificate is valid. It emits the derivation the
certificate describes; VeriPB is the only judge. A wrong certificate makes the final step fail to
reach 0 >= 1, so VeriPB rejects it.

How the linear algebra becomes cutting planes (see TRANSLATOR.md for the proof):

1. Cut lemma. If a functional z has z(v(s)) != 0 on a forced block s, every parse of s uses an entry e
   with z(v(e)) != 0. Summing flow conservation over the nodes reachable without such entries gives
   the clause  sum_{e : z(v(e)) != 0} x_e >= 1.
2. Spanning lemma. Fix a subspace S of dimension m that every dictionary on the current branch must
   span, and functionals z_1..z_m dual to a basis of S. For a subspace Y of coefficient vectors,
   let A_Y be the entries whose vector some c in Y does not annihilate. Then x(A_Y) >= dim Y, derived
   by induction: add the constraints for the distinct hyperplanes {c in Y : c.w_e = 0} (e in A_Y); every
   entry of A_Y appears in all but one of the t summands, so dividing by t-1 and rounding up gives dim Y.
   The number of steps equals the number of distinct subspaces visited, which grows exponentially
   with dim S. This is the reason the translation is infeasible at the paper's scale.
3. Tree. Each branch group G at a node gets a fresh literal g (introduced by redundance) with
   g -> OR(G) and OR(G) -> g. Base constraints that use the branch assumption carry ~g. A leaf yields
   the clause "not all groups on this path"; nodes resolve their children's clauses with the cover
   clause of the branch position.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERIFIER = HERE.parents[1] / "algorithm_solver/literals/capacity-hybrid-certificate-v1/verify_independent.py"
VERIFIER_SHA256 = "dabbce2d978eeffd8e1ae13cf0c331f5dc6ef14c054e0e9688e88508a2a942c0"


def _load_w2():
    data = VERIFIER.read_bytes()
    if hashlib.sha256(data).hexdigest() != VERIFIER_SHA256:
        raise SystemExit(f"{VERIFIER} differs from the pinned W2 helper")
    spec = importlib.util.spec_from_file_location("sixbit_verify_independent", VERIFIER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


W2 = _load_w2()


# ----------------------------------------------------------------------------- field helpers
def inv(a, p):
    return pow(a, p - 2, p)


def rref(rows, p):
    """Return (basis rows in RREF as tuples, pivot list)."""
    basis, pivots = [], []
    for raw in rows:
        v = [x % p for x in raw]
        for row, piv in zip(basis, pivots):
            if v[piv]:
                k = v[piv]
                v = [(a - k * b) % p for a, b in zip(v, row)]
        piv = next((i for i, x in enumerate(v) if x), None)
        if piv is None:
            continue
        s = inv(v[piv], p)
        v = [(x * s) % p for x in v]
        for i, row in enumerate(basis):
            if row[piv]:
                k = row[piv]
                basis[i] = [(a - k * b) % p for a, b in zip(row, v)]
        basis.append(v)
        pivots.append(piv)
    order = sorted(range(len(basis)), key=lambda i: pivots[i])
    return tuple(tuple(basis[i]) for i in order), [pivots[i] for i in order]


def dot(a, b, p):
    return sum(x * y for x, y in zip(a, b)) % p


def kernel_in(basis, w, p):
    """Basis of {c in span(basis) : c . w = 0} (basis rows are coefficient vectors)."""
    vals = [dot(r, w, p) for r in basis]
    j = next((i for i, x in enumerate(vals) if x), None)
    if j is None:
        return basis
    out = []
    for i, r in enumerate(basis):
        if i == j:
            continue
        k = vals[i] * inv(vals[j], p) % p
        out.append(tuple((a - k * b) % p for a, b in zip(r, basis[j])))
    return rref(out, p)[0]


# ----------------------------------------------------------------------------- problem model
class Model:
    """Forced blocks, eligible entries inside blocks, arcs, and the OPB encoding for budget K."""

    def __init__(self, programs, prime, base, cap=W2.MAX_BYTES_W2):
        self.programs = programs
        self.p, self.b = prime, base
        self.letters = sorted(set("".join(programs)))
        self.col = {c: i for i, c in enumerate(self.letters)}
        self.blocks = W2.compute_forced_blocks_w2(programs)
        eligible = W2.compute_eligible_w2(programs, cap)
        self.arcs = []          # (block index, a, b, entry)
        self.out_arcs = defaultdict(list)
        self.in_arcs = defaultdict(list)
        words = set()
        for bi, s in enumerate(self.blocks):
            for a in range(len(s)):
                for c in range(a + 1, len(s) + 1):
                    w = s[a:c]
                    if len(w.encode("utf-8")) > cap:
                        break
                    if w in eligible:
                        k = len(self.arcs)
                        self.arcs.append((bi, a, c, w))
                        self.out_arcs[(bi, a)].append(k)
                        self.in_arcs[(bi, c)].append(k)
                        words.add(w)
        self.words = sorted(words)
        self.word_id = {w: i for i, w in enumerate(self.words)}
        self.vec = {w: self.vector(w) for w in self.words}
        self.block_vec = [self.vector(s) for s in self.blocks]

    def vector(self, w):
        v = [0] * len(self.letters)
        wt = 1
        for ch in w:
            v[self.col[ch]] = (v[self.col[ch]] + wt) % self.p
            wt = wt * self.b % self.p
        return tuple(v)

    @staticmethod
    def xv(i):
        return f"x{i}"

    @staticmethod
    def yv(k):
        return f"y{k}"

    def encode_opb(self, budget):
        """Constraint IDs are recorded so the proof can refer to them."""
        lines, ids = [], {}
        nid = 0

        def add(key, text):
            nonlocal nid
            nid += 1
            ids[key] = nid
            lines.append(text)

        for bi, s in enumerate(self.blocks):
            n = len(s)
            terms = " ".join(f"1 {self.yv(k)}" for k in self.out_arcs[(bi, 0)])
            add(("src", bi), f"{terms} >= 1 ;" if terms else "0 x0 >= 1 ;")
            for v in range(1, n):
                t = [f"1 {self.yv(k)}" for k in self.out_arcs[(bi, v)]]
                t += [f"-1 {self.yv(k)}" for k in self.in_arcs[(bi, v)]]
                add(("cons", bi, v), (" ".join(t) if t else "0 x0") + " >= 0 ;")
        for k, (bi, a, c, w) in enumerate(self.arcs):
            add(("link", k), f"1 {self.xv(self.word_id[w])} 1 ~{self.yv(k)} >= 1 ;")
        terms = " ".join(f"-1 {self.xv(i)}" for i in range(len(self.words)))
        add(("budget",), f"{terms} >= {-budget} ;")
        nvars = len(self.words) + len(self.arcs) + 1
        header = f"* #variable= {nvars} #constraint= {len(lines)}\n"
        return header + "\n".join(lines) + "\n", ids


# ----------------------------------------------------------------------------- proof writer
class Proof:
    def __init__(self, n_formula):
        self.lines = ["pseudo-Boolean proof version 3.0", f"f {n_formula} ;"]
        self.next_id = n_formula + 1
        self.fresh = 0

    def pol(self, rpn):
        self.lines.append(f"pol {rpn} ;")
        cid = self.next_id
        self.next_id += 1
        return cid

    def red(self, constraint, witness):
        self.lines.append(f"red {constraint} : {witness} ;")
        cid = self.next_id
        self.next_id += 1
        return cid

    def sum_rpn(self, items):
        """items: list of constraint ids or literal-axiom strings; returns RPN that adds them."""
        items = [str(i) for i in items]
        if not items:
            raise ValueError("empty sum")
        out = [items[0]]
        for it in items[1:]:
            out += [it, "+"]
        return " ".join(out)

    def finish(self, contradiction_id):
        self.lines += ["output NONE ;", f"conclusion UNSAT : {contradiction_id} ;", "end pseudo-Boolean proof ;"]
        return "\n".join(self.lines) + "\n"


class Translator:
    def __init__(self, model, ids, proof, budget, stats):
        self.m, self.ids, self.P, self.K, self.stats = model, ids, proof, budget, stats
        self.cut_cache = {}
        R, _ = rref(model.block_vec, model.p)
        self.R = R
        self.rank = len(R)

    # -- cut lemma -----------------------------------------------------------------------------
    def cut_clause(self, bi, pred):
        """Derive sum_{e in pred-words of block bi} x_e >= 1 (saturated) via a flow cut.

        S = nodes reachable from 0 along arcs whose word fails pred. Returns (constraint id, word set)."""
        m, P = self.m, self.P
        n = len(m.blocks[bi])
        S, stack = {0}, [0]
        while stack:
            v = stack.pop()
            for k in m.out_arcs[(bi, v)]:
                _, _, c, w = m.arcs[k]
                if not pred(w) and c not in S:
                    S.add(c)
                    stack.append(c)
        items = [self.ids[("src", bi)]]
        items += [self.ids[("cons", bi, v)] for v in sorted(S) if v != 0]
        leaving, entering = [], []
        for v in S:
            for k in m.out_arcs[(bi, v)]:
                if m.arcs[k][2] not in S:
                    leaving.append(k)
        for v in S:
            if v == 0:
                continue
            for k in m.in_arcs[(bi, v)]:
                if m.arcs[k][1] not in S:
                    entering.append(k)
        items += [m.yv(k) for k in entering]                 # cancel -y on arcs entering S
        items += [self.ids[("link", k)] for k in leaving]   # y_k -> x_word
        self.stats["cut_steps"] += 1
        rpn = self.P.sum_rpn(items) + " s"
        words = {m.arcs[k][3] for k in leaving}
        # ~y literals of leaving arcs cancel: leaving y (>=1 total) + (x + ~y) per arc.
        return self.P.pol(rpn), words

    def position_cover(self, bi, pos):
        """Clause: some entry covering offset pos of block bi (cut after node pos)."""
        m = self.m
        items = [self.ids[("src", bi)]] + [self.ids[("cons", bi, v)] for v in range(1, pos + 1)]
        leaving = [k for v in range(0, pos + 1) for k in m.out_arcs[(bi, v)] if m.arcs[k][2] > pos]
        items += [self.ids[("link", k)] for k in leaving]
        self.stats["cut_steps"] += 1
        return self.P.pol(self.P.sum_rpn(items) + " s"), {m.arcs[k][3] for k in leaving}

    # -- spanning lemma -----------------------------------------------------------------------
    def spanning_bound(self, S_basis, path):
        """Derive  sum_{all x} x + sum c_g ~g >= dim S  for the current branch.

        path: list of (literal name, group word set, subspace S_i basis after this group)."""
        m, P, p = self.m, self.P, self.m.p
        S, pivots = rref(S_basis, p)
        dim = len(S)
        # coefficient view: w_e = (u_e[pivot_i])_i ; functional c -> z = sum c_i e*_{pivot_i}
        W = {w: tuple(m.vec[w][q] for q in pivots) for w in m.words}
        path_lits = [lit for lit, _, _ in path]
        memo = {}

        def A(Y):
            return {w for w, ww in W.items() if any(dot(c, ww, p) for c in Y)}

        def base(c):
            # z(u) = sum_i c_i u[pivot_i]
            def z_of(u):
                return sum(ci * u[q] for ci, q in zip(c, pivots)) % p
            target = {w for w, ww in W.items() if dot(c, ww, p)}
            for bi, bv in enumerate(m.block_vec):
                if z_of(bv):
                    key = (bi, tuple(sorted(target)))
                    if key not in self.cut_cache:
                        self.cut_cache[key] = self.cut_clause(bi, lambda w, c=c: z_of(m.vec[w]) != 0)
                    cid, words = self.cut_cache[key]
                    extra = sorted(target - words)
                    items = [cid] + [m.xv(m.word_id[w]) for w in extra] + [f"~{l}" for l in path_lits]
                    return P.pol(P.sum_rpn(items)) if len(items) > 1 else cid
            # z vanishes on R: use the first branch group whose subspace z does not annihilate
            for lit, group, Si in path:
                if any(z_of(row) for row in Si):
                    extra = sorted(target - group)
                    items = [self.group_def[lit]] + [m.xv(m.word_id[w]) for w in extra]
                    items += [f"~{l}" for l in path_lits if l != lit]
                    self.stats["group_bases"] += 1
                    return P.pol(P.sum_rpn(items))
            # No justification exists: emit the weakest honest constraint (none); VeriPB will fail later.
            self.stats["unjustified_bases"] += 1
            return P.pol(P.sum_rpn([m.xv(m.word_id[w]) for w in sorted(target)] or ["x0"]))

        def claim(Y):
            Y = rref(Y, p)[0]
            if Y in memo:
                return memo[Y]
            if len(Y) == 1:
                cid = base(Y[0])
                memo[Y] = cid
                self.stats["subspaces"] += 1
                return cid
            fam = {}
            for w in A(Y):
                H = kernel_in(Y, W[w], p)
                fam.setdefault(H, None)
            if len(Y) == self.stats.get("_top_dim"):
                self.stats["top_family"] = max(self.stats["top_family"], len(fam))
            if self.max_subspaces and self.stats["subspaces"] >= self.max_subspaces:
                raise RuntimeError(f"subspace limit {self.max_subspaces} reached at dim {len(Y)}")
            if len(fam) < 2:
                # add another hyperplane of Y (drop the first basis row)
                fam.setdefault(rref(Y[1:], p)[0], None)
            ids = [claim(H) for H in fam]
            t = len(ids)
            rpn = P.sum_rpn(ids)
            # Every entry of A(Y) has its kernel hyperplane in the family, so it appears in t-1 summands.
            if t > 2:
                rpn += f" {t - 1} d"
            cid = P.pol(rpn)
            memo[Y] = cid
            self.stats["subspaces"] += 1
            return cid

        Z = tuple(tuple(1 if i == j else 0 for j in range(dim)) for i in range(dim))
        self.stats["_top_dim"] = dim
        top = claim(Z)
        rest = sorted(set(m.words) - A(Z))
        items = [top] + [m.xv(m.word_id[w]) for w in rest]
        top_all = P.pol(P.sum_rpn(items)) if rest else top
        self.stats["max_dim"] = max(self.stats["max_dim"], dim)
        return top_all

    def close_branch(self, S_basis, path):
        """Clause over ~path literals (or contradiction at the root)."""
        top = self.spanning_bound(S_basis, path)
        cid = self.P.pol(f"{top} {self.ids[('budget',)]} + s")
        return cid

    # -- tree ---------------------------------------------------------------------------------
    def phi(self, kernel, u):
        return tuple(dot(z, u, self.m.p) for z in kernel)

    def node(self, cert, idx, path, F_basis):
        """Returns id of clause  sum_{path} ~g >= 1  (0 >= 1 at the root)."""
        m, p = self.m, self.m.p
        nd = cert["nodes"][idx]
        kernel = cert["kernel"]
        bi = m.blocks.index(nd["block"]) if nd["block"] in m.blocks else None
        cover_id, cover_words = self.position_cover(bi, nd["position"])
        Fsp = rref(F_basis, p)[0] if F_basis else ()
        groups = defaultdict(set)
        for w in cover_words:
            ext = rref(list(Fsp) + [self.phi(kernel, m.vec[w])], p)[0]
            groups[ext].add(w)
        child_by_space = {}
        for ch in nd.get("children", []):
            child_by_space[rref(cert["nodes"][ch]["space"], p)[0] if cert["nodes"][ch]["space"] else ()] = ch
        clauses, gdefs = [], []
        for ext, words in sorted(groups.items()):
            lit = f"g{self.P.fresh}"
            self.P.fresh += 1
            wl = sorted(words)
            # g -> OR(words)   and   OR(words) -> g
            c1 = self.P.red(" ".join(f"1 {m.xv(m.word_id[w])}" for w in wl) + f" 1 ~{lit} >= 1", f"{lit} 0")
            c2 = self.P.red(" ".join(f"1 ~{m.xv(m.word_id[w])}" for w in wl) + f" {len(wl)} {lit} >= {len(wl)}", f"{lit} 1")
            self.group_def[lit] = c1
            gdefs.append((lit, c2, len(wl)))
            rep = wl[0]
            prevS = path[-1][2] if path else self.R
            Si = rref(list(prevS) + [m.vec[rep]], p)[0]
            newpath = path + [(lit, set(words), Si)]
            if nd["spare"] == 0:
                self.stats["leaf_groups"] += 1
                clauses.append(self.close_branch(Si, newpath))
            elif ext in child_by_space:
                clauses.append(self.node(cert, child_by_space[ext], newpath, list(ext)))
            else:
                self.stats["missing_children"] += 1          # leave the gap; VeriPB will reject
        # combine: cover clause + definitions give sum g >= 1; children give (~path or ~g_i)
        items = [cover_id] + [c2 for _, c2, _ in gdefs]
        sum_g = self.P.pol(self.P.sum_rpn(items) + " s")
        c = len(clauses)
        if c == 0:
            return sum_g
        res = self.P.pol(self.P.sum_rpn([sum_g] + clauses) + (f" {c} d" if c > 1 else ""))
        return res


def translate(programs, cert, out_opb, out_pbp, cap=W2.MAX_BYTES_W2, max_subspaces=0):
    prime, base = cert["prime"], cert["base"]
    budget = cert["refutes"]
    m = Model(programs, prime, base, cap)
    opb, ids = m.encode_opb(budget)
    Path(out_opb).write_text(opb)
    P = Proof(len(ids))
    stats = defaultdict(int)
    T = Translator(m, ids, P, budget, stats)
    T.group_def = {}
    T.max_subspaces = max_subspaces
    try:
        if cert.get("schema") == "bits-rank/v1":
            final = T.close_branch(list(T.R), [])
        elif cert.get("schema") == "bits-defect-tree/v1":
            final = T.node(cert, 0, [], [])
        else:
            raise SystemExit("unsupported certificate schema")
    except RuntimeError as exc:
        stats.pop("_top_dim", None)
        stats.update(aborted=str(exc), words=len(m.words), arcs=len(m.arcs), blocks=len(m.blocks), rank=T.rank,
                     proof_lines_so_far=len(P.lines), opb_bytes=len(opb.encode()))
        return dict(stats)
    Path(out_pbp).write_text(P.finish(final))
    stats.pop("_top_dim", None)
    stats.update(words=len(m.words), arcs=len(m.arcs), blocks=len(m.blocks), rank=T.rank,
                 proof_lines=len(P.lines), opb_bytes=len(opb.encode()), pbp_bytes=Path(out_pbp).stat().st_size)
    return dict(stats)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("instance", help="JSON with a 'programs' list of strings")
    ap.add_argument("certificate")
    ap.add_argument("out_opb")
    ap.add_argument("out_pbp")
    ap.add_argument("--max-subspaces", type=int, default=0, help="abort after this many derived subspace bounds")
    ap.add_argument("--no-cap", action="store_true", help="no length cap (uncapped W2)")
    a = ap.parse_args()
    programs = json.loads(Path(a.instance).read_text(encoding="utf-8"))["programs"]
    cert = json.loads(Path(a.certificate).read_text(encoding="utf-8"))
    cap = 10**9 if a.no_cap else W2.MAX_BYTES_W2
    print(json.dumps(translate(programs, cert, a.out_opb, a.out_pbp, cap=cap, max_subspaces=a.max_subspaces)))


if __name__ == "__main__":
    main()
