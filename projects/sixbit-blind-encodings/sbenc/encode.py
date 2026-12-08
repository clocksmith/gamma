"""OPB and WCNF encodings of the shared-dictionary capacity problem.

Variables
  x_s        entry s is in the dictionary (one per candidate entry; objective sum x_s)
  c_{b,k}    block b is cut at local boundary k (1 <= k < |b|); boundaries 0 and |b| are cut
  y_{b,i,j}  the parse of block b uses segment [i, j) (one per eligible interval inside a unique block)

Core constraints (both formats)
  link      y_{b,i,j} -> x_{b[i:j]}
  OPB flow  for every boundary k of b:  sum_j y_{b,k,j} = c_{b,k}   and   sum_i y_{b,i,k} = c_{b,k}
            (c_{b,0} = c_{b,|b|} = 1). Out-degree = in-degree = 1 on cut nodes and 0 elsewhere, so the
            y's form exactly one path 0 -> |b|: the parse.
  WCNF      c_{b,k} -> OR_j y_{b,k,j} (forward), c_{b,k} -> OR_i y_{b,i,k} (backward),
            y_{b,i,j} -> c_{b,i}, y_{b,i,j} -> c_{b,j}. Without at-most-one constraints a model may
            mark extra cuts, but following any chosen segment out of every reached cut from 0 yields a
            parse of b from entries with x = 1 (soundness); the exact parse satisfies every clause
            (completeness).

Strengthening (each optional; soundness arguments in README.md)
  blocks    forced cuts split files into blocks; identical blocks are encoded once
  usage     x_s -> OR of y over the occurrences of s (an unused entry can be dropped)
  cover     for positions whose covering candidate set is small: OR of x_s over entries that can
            cover that position (implied clause over x only)
  merge     y_{i,k} & y_{k,j} -> not x_{b[i:j]} when j - i <= merge_max (a parse with a mergeable
            adjacent pair is never needed: merging keeps validity and shortens the parse)
  amo       (WCNF only, optional) at-most-one segment out of / into each boundary, sequential counter
"""

from __future__ import annotations

import io
import json
from dataclasses import dataclass, field

from .instance import Analysis


@dataclass
class Options:
    usage: bool = True
    cover_max: int = 64          # 0 disables cover clauses
    merge_max: int = 0           # 0 disables merge symmetry breaking
    K: int | None = None         # budget: add sum x <= K
    objective: bool = True       # OPB: include min objective (False = pure decision with K)


@dataclass
class Model:
    n_vars: int
    x_of: dict                    # xid -> var
    strings: dict                 # var -> string
    blocks: list                  # per unique block: dict(text, c, y)
    false_var: int = 0
    stats: dict = field(default_factory=dict)


def build(an: Analysis) -> Model:
    nv = 0
    x_of = {}
    strings = {}
    for xid in sorted(an.strings):
        nv += 1
        x_of[xid] = nv
        strings[nv] = an.strings[xid]
    blocks = []
    for blk in an.blocks:
        n = len(blk.text)
        c = {0: True, n: True}
        for k in range(1, n):
            nv += 1
            c[k] = nv
        y = []                     # (var, i, j, xvar)
        for i, row in enumerate(blk.intervals):
            for j, xid in row:
                nv += 1
                y.append((nv, i, j, x_of[xid]))
        blocks.append({"text": blk.text, "c": c, "y": y, "count": blk.count})
    nv += 1                        # constant-false helper (OPB has no empty constraint)
    return Model(n_vars=nv, x_of=x_of, strings=strings, blocks=blocks, false_var=nv)


def _lit(v: int, pos: bool = True, opb: bool = True) -> str:
    if opb:
        return f"x{v}" if pos else f"~x{v}"
    return str(v if pos else -v)


def _cover_clauses(model: Model, cover_max: int):
    """Implied clauses over x: every position is covered by some used segment."""
    if cover_max <= 0:
        return []
    seen = set()
    out = []
    for blk in model.blocks:
        n = len(blk["text"])
        starts = [[] for _ in range(n)]
        for v, i, j, xv in blk["y"]:
            starts[i].append((j, xv))
        maxlen = max((j - i for _, i, j, _ in blk["y"]), default=1)
        for p in range(n):
            cover = set()
            too_big = False
            for i in range(p, max(-1, p - maxlen), -1):
                row = starts[i]
                if not row or row[-1][0] <= p:
                    continue
                for j, xv in row:
                    if j > p:
                        cover.add(xv)
                if len(cover) > cover_max:
                    too_big = True
                    break
            if too_big or not cover:
                continue
            key = frozenset(cover)
            if key in seen:
                continue
            seen.add(key)
            out.append(sorted(cover))
    # drop clauses subsumed by a smaller one (cheap pass: check sorted by size)
    out.sort(key=len)
    kept = []
    kept_sets = []
    for cl in out:
        s = set(cl)
        if any(k <= s for k in kept_sets if len(k) <= len(s)):
            continue
        kept.append(cl)
        kept_sets.append(s)
    return kept


def _merge_clauses(model: Model, merge_max: int):
    if merge_max <= 1:
        return []
    out = []
    for blk in model.blocks:
        by_start = {}
        by_end = {}
        for v, i, j, xv in blk["y"]:
            by_start.setdefault(i, []).append((j, v, xv))
            by_end.setdefault(j, []).append((i, v, xv))
        seg = {(i, j): (v, xv) for v, i, j, xv in blk["y"]}
        for (i, j), (v, xv) in seg.items():
            if j - i > merge_max or j - i < 2:
                continue
            for k in range(i + 1, j):
                a = seg.get((i, k))
                b = seg.get((k, j))
                if a and b:
                    out.append((a[0], b[0], xv))
    return out


def write_opb(model: Model, opt: Options, path: str) -> dict:
    body = io.StringIO()
    body.write(f"+1 ~x{model.false_var} >= 1 ;\n")
    ncons = 1
    neq = 0
    w = body.write
    usage = {}
    for blk in model.blocks:
        c = blk["c"]
        n = len(blk["text"])
        out_terms = {k: [] for k in range(n + 1)}
        in_terms = {k: [] for k in range(n + 1)}
        for v, i, j, xv in blk["y"]:
            out_terms[i].append(v)
            in_terms[j].append(v)
            w(f"+1 x{xv} -1 x{v} >= 0 ;\n")
            ncons += 1
            if opt.usage:
                usage.setdefault(xv, []).append(v)
        for k in range(n + 1):
            for terms, skip in ((out_terms[k], k == n), (in_terms[k], k == 0)):
                if skip:
                    continue
                s = " ".join(f"+1 x{v}" for v in terms)
                if not terms:
                    # nothing can start/end here: the boundary is not a cut (or the block is infeasible)
                    w(f"+1 x{model.false_var} >= 1 ;\n" if c[k] is True else f"+1 ~x{c[k]} >= 1 ;\n")
                    ncons += 1
                    continue
                if c[k] is True:
                    w(f"{s} = 1 ;\n")
                else:
                    w(f"{s} -1 x{c[k]} = 0 ;\n")
                ncons += 1
                neq += 1
    if opt.usage:
        for xv, ys in usage.items():
            w(" ".join(f"+1 x{v}" for v in ys) + f" -1 x{xv} >= 0 ;\n")
            ncons += 1
    covers = _cover_clauses(model, opt.cover_max)
    for cl in covers:
        w(" ".join(f"+1 x{v}" for v in cl) + " >= 1 ;\n")
        ncons += 1
    merges = _merge_clauses(model, opt.merge_max)
    for a, b, xv in merges:
        w(f"+1 ~x{a} +1 ~x{b} +1 ~x{xv} >= 1 ;\n")
        ncons += 1
    xs = sorted(model.strings)
    if opt.K is not None:
        w(" ".join(f"-1 x{v}" for v in xs) + f" >= {-opt.K} ;\n")
        ncons += 1
    with open(path, "w") as fh:
        fh.write(f"* #variable= {model.n_vars} #constraint= {ncons} #equal= {neq} intsize= 1\n")
        if opt.objective:
            fh.write("min: " + " ".join(f"+1 x{v}" for v in xs) + " ;\n")
        fh.write(body.getvalue())
    return {"vars": model.n_vars, "constraints": ncons, "equalities": neq, "cover": len(covers),
            "merge": len(merges)}


def _seq_amo(lits, nv, emit):
    """Sequential-counter at-most-one over lits; returns new variable count."""
    if len(lits) <= 1:
        return nv
    if len(lits) <= 5:
        for a in range(len(lits)):
            for b in range(a + 1, len(lits)):
                emit([-lits[a], -lits[b]])
        return nv
    prev = None
    for idx, l in enumerate(lits):
        if idx < len(lits) - 1:
            nv += 1
            s = nv
            emit([-l, s])
            if prev is not None:
                emit([-prev, s])
                emit([-prev, -l])
            prev = s
        else:
            emit([-prev, -l])
    return nv


def write_wcnf(model: Model, opt: Options, path: str, amo: bool = False) -> dict:
    hard = io.StringIO()
    nh = 0
    nv = model.n_vars

    def emit(cl):
        nonlocal nh
        hard.write("h " + " ".join(map(str, cl)) + " 0\n")
        nh += 1

    emit([-model.false_var])
    usage = {}
    for blk in model.blocks:
        c = blk["c"]
        n = len(blk["text"])
        out_terms = {k: [] for k in range(n + 1)}
        in_terms = {k: [] for k in range(n + 1)}
        for v, i, j, xv in blk["y"]:
            out_terms[i].append(v)
            in_terms[j].append(v)
            emit([-v, xv])
            if c[i] is not True:
                emit([-v, c[i]])
            if c[j] is not True:
                emit([-v, c[j]])
            if opt.usage:
                usage.setdefault(xv, []).append(v)
        for k in range(n + 1):
            for terms, skip in ((out_terms[k], k == n), (in_terms[k], k == 0)):
                if skip:
                    continue
                if c[k] is True:
                    emit(terms if terms else [model.false_var])
                else:
                    emit([-c[k]] + terms)
                if amo:
                    nv = _seq_amo(terms, nv, emit)
    if opt.usage:
        for xv, ys in usage.items():
            emit([-xv] + ys)
    covers = _cover_clauses(model, opt.cover_max)
    for cl in covers:
        emit(cl)
    merges = _merge_clauses(model, opt.merge_max)
    for a, b, xv in merges:
        emit([-a, -b, -xv])
    if opt.K is not None:
        raise ValueError("WCNF is the optimisation encoding; decide |D| <= K by comparing the optimum "
                         "(or use the OPB encoding with --K)")
    with open(path, "w") as fh:
        fh.write(f"c sixbit-blind-encodings vars={nv}\n")
        fh.write(hard.getvalue())
        for v in sorted(model.strings):
            fh.write(f"1 -{v} 0\n")
    return {"vars": nv, "hard": nh, "soft": len(model.strings), "cover": len(covers),
            "merge": len(merges)}


def write_map(model: Model, path: str):
    with open(path, "w") as fh:
        json.dump({"x": {str(v): s for v, s in model.strings.items()}}, fh)
