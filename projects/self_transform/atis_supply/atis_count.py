#!/usr/bin/env python3
"""Step 0 supply and rival-ceiling counter for ATIS reporting SQL (G3 / G4).

Runs strictly read-only on local JSON + SQLite files; zero model runs, zero downloads.
Emits aggregate counts and totals ONLY (never prints questions, SQL text, keys, or DB rows).
Uses explicit `require()` checks raising ValueError (never `assert`, safe under `python -O`).

Usage:
    python3 -B atis_count.py TRAIN_JSON DEV_JSON ATIS_SQLITE [--dev-sha256 HEX] [--out REPORT.json]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sqlite3
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

EXPECTED_TRAIN_SHA256 = "f81f7c5eec6adde8ad7c5d79ecc79b9589e80e26573eabe239d1b41a71f00e36"
EXPECTED_SQLITE_SHA256 = "6cf29523bf21199282faaba386ff4e571d61cae6d2d60f1cdd10a5f53437c141"
SQLITE_STEP_LIMIT = 30_000_000
SQLITE_PROGRESS_INTERVAL = 10_000
WINDOW_TOKENS = 8_192

SQL_TOKEN_RE = re.compile(
    r"""
    '(?:''|[^'])*'               |  # single-quoted string
    "(?:""|[^"])*"               |  # double-quoted string
    <=|>=|<>|!=|=|<|>            |  # comparison operators
    [(),.;*+-/]                  |  # punctuation
    [A-Za-z_][A-Za-z0-9_]*       |  # identifiers / keywords
    \d+(?:\.\d+)?                   # numeric literals
    """,
    re.VERBOSE,
)
WORD_PUNCT_RE = re.compile(r"\w+|[^\w\s]")
ALIAS_SUFFIX_RE = re.compile(r"^([a-z_]+)alias\d+$")
SQL_KEYWORDS = {
    "select", "distinct", "from", "where", "join", "inner", "left", "right",
    "outer", "cross", "on", "as", "and", "or", "not", "in", "exists", "is",
    "null", "like", "between", "group", "by", "having", "order", "asc", "desc",
    "limit", "offset", "union", "intersect", "except", "all", "case", "when",
    "then", "else", "end",
}
AGG_FUNCS = {"min", "max", "count", "sum", "avg"}
FLIP_OP = {"<": ">", ">": "<", "<=": ">=", ">=": "<=", "=": "=", "!=": "!=", "<>": "!="}


def require(cond: bool, msg: str) -> None:
    """Fail-closed check that cannot be stripped by `python -O`."""
    if not cond:
        raise ValueError(msg)


def est_tokens_bytes(text: str) -> int:
    return max(1, math.ceil(len(text.encode("utf-8")) / 4.0))


def est_tokens_wordpunct(text: str) -> int:
    return max(1, len(WORD_PUNCT_RE.findall(text)))


def tokenize_sql(sql: str) -> list[str]:
    return SQL_TOKEN_RE.findall(sql)


def _strip_quotes(tok: str) -> str:
    if len(tok) >= 2 and tok[0] == tok[-1] and tok[0] in ("'", '"'):
        q = tok[0]
        return tok[1:-1].replace(q + q, q)
    return tok


def _is_quoted(tok: str) -> bool:
    return len(tok) >= 2 and tok[0] == tok[-1] and tok[0] in ("'", '"')


def _is_number(tok: str) -> bool:
    return bool(re.fullmatch(r"\d+(?:\.\d+)?", tok))


def _norm_op(op: str) -> str:
    return "!=" if op == "<>" else op


def _split_top_level(tokens: list[str], sep: str) -> list[list[str]]:
    parts: list[list[str]] = []
    cur: list[str] = []
    depth = 0
    for tok in tokens:
        if tok == "(":
            depth += 1
        elif tok == ")":
            depth = max(0, depth - 1)
        if depth == 0 and tok.lower() == sep:
            parts.append(cur)
            cur = []
        else:
            cur.append(tok)
    parts.append(cur)
    return parts


def _find_matching_paren(tokens: list[str], start: int) -> int:
    depth = 0
    for i in range(start, len(tokens)):
        if tokens[i] == "(":
            depth += 1
        elif tokens[i] == ")":
            depth -= 1
            if depth == 0:
                return i
    return len(tokens) - 1


def _resolve_col(tok_a: str, tok_b: str | None, alias_map: dict[str, str]) -> tuple[str, str | None]:
    """Resolve `alias.col` -> `(base_table.col, raw_alias)`."""
    if tok_b is not None:
        al = tok_a.lower()
        col = tok_b.lower()
        base = alias_map.get(al)
        if base is None:
            m = ALIAS_SUFFIX_RE.match(al)
            base = m.group(1) if m else al
        return f"{base}.{col}", al
    return tok_a.lower(), None


def _parse_select_atoms(
    tokens: list[str],
    var_types: dict[str, str],
    atoms: set[str],
    outer_aliases: dict[str, str] | None = None,
) -> str:
    """Recursively extract canonical convention atoms from a SELECT/set-op token list."""
    while tokens and tokens[0] == "(" and _find_matching_paren(tokens, 0) == len(tokens) - 1:
        tokens = tokens[1:-1]
    if not tokens:
        return "empty"

    # Handle top-level UNION / INTERSECT / EXCEPT
    for setop in ("union", "intersect", "except"):
        parts = _split_top_level(tokens, setop)
        if len(parts) > 1:
            atoms.add(f"SETOP:{setop.upper()}")
            targets = []
            for p in parts:
                if p and p[0].lower() == "all":
                    p = p[1:]
                targets.append(_parse_select_atoms(p, var_types, atoms, outer_aliases))
            return targets[0]

    # Locate top-level clause boundaries
    clause_positions: list[tuple[int, str]] = []
    depth = 0
    i = 0
    n = len(tokens)
    while i < n:
        tl = tokens[i].lower()
        if tokens[i] == "(":
            depth += 1
        elif tokens[i] == ")":
            depth = max(0, depth - 1)
        elif depth == 0:
            if tl in ("select", "from", "where", "having", "limit"):
                clause_positions.append((i, tl))
            elif tl in ("group", "order") and i + 1 < n and tokens[i + 1].lower() == "by":
                clause_positions.append((i, f"{tl}_by"))
                i += 1
        i += 1

    clauses: dict[str, list[str]] = {}
    for idx_c, (pos, name) in enumerate(clause_positions):
        start = pos + (2 if name in ("group_by", "order_by") else 1)
        end = clause_positions[idx_c + 1][0] if idx_c + 1 < len(clause_positions) else n
        clauses[name] = tokens[start:end]

    # 1. Parse FROM / JOIN to build alias_map and extract ON join predicates & derived tables
    alias_map: dict[str, str] = dict(outer_aliases or {})
    from_toks = clauses.get("from", [])
    on_expr_chunks: list[list[str]] = []

    fi = 0
    fn = len(from_toks)
    while fi < fn:
        tl = from_toks[fi].lower()
        if tl in (",", "inner", "left", "right", "outer", "cross", "join"):
            fi += 1
            continue
        if tl == "on":
            fi += 1
            chunk: list[str] = []
            d = 0
            while fi < fn:
                w = from_toks[fi].lower()
                if from_toks[fi] == "(":
                    d += 1
                elif from_toks[fi] == ")":
                    d = max(0, d - 1)
                elif d == 0 and w in (",", "inner", "left", "right", "outer", "cross", "join"):
                    break
                chunk.append(from_toks[fi])
                fi += 1
            if chunk:
                on_expr_chunks.append(chunk)
            continue
        if from_toks[fi] == "(":
            end_p = _find_matching_paren(from_toks, fi)
            sub_target = _parse_select_atoms(from_toks[fi + 1 : end_p], var_types, atoms, alias_map)
            atoms.add(f"SUBQ:FROM({sub_target})")
            fi = end_p + 1
            if fi < fn and from_toks[fi].lower() == "as":
                fi += 1
            if fi < fn and from_toks[fi].lower() not in (",", "join", "inner", "left", "right", "on"):
                alias_map[from_toks[fi].lower()] = f"subq:{sub_target}"
                fi += 1
            continue
        table = tl
        alias_map[table] = table
        fi += 1
        if fi < fn and from_toks[fi].lower() == "as":
            fi += 1
            if fi < fn:
                alias_map[from_toks[fi].lower()] = table
                fi += 1
        elif fi < fn and from_toks[fi].lower() not in SQL_KEYWORDS and from_toks[fi] not in (",", "(", ")"):
            alias_map[from_toks[fi].lower()] = table
            fi += 1

    def _parse_expr(expr: list[str], prefix_tag: str = "") -> None:
        if not expr:
            return
        k = 0
        m = len(expr)

        def read_operand(pos: int) -> tuple[str, str | None, str | None, int]:
            if pos >= m:
                return "other", "", None, pos
            tok = expr[pos]
            tl = tok.lower()
            if tok == "(":
                end_p = _find_matching_paren(expr, pos)
                inner = expr[pos + 1 : end_p]
                if inner and inner[0].lower() == "select":
                    targ = _parse_select_atoms(inner, var_types, atoms, alias_map)
                    return "subq", targ, None, end_p + 1
                _parse_expr(inner, prefix_tag)
                return "other", "", None, end_p + 1
            if tl in AGG_FUNCS and pos + 1 < m and expr[pos + 1] == "(":
                end_p = _find_matching_paren(expr, pos + 1)
                inner = expr[pos + 2 : end_p]
                has_dist = any(x.lower() == "distinct" for x in inner)
                inner_clean = [x for x in inner if x.lower() != "distinct"]
                if len(inner_clean) >= 3 and inner_clean[1] == ".":
                    col_n, al_n = _resolve_col(inner_clean[0], inner_clean[2], alias_map)
                elif inner_clean:
                    col_n, al_n = inner_clean[0].lower(), None
                else:
                    col_n, al_n = "*", None
                fn_tag = f"{tl.upper()}_DISTINCT" if has_dist else tl.upper()
                return "agg", f"{fn_tag}({col_n})", al_n, end_p + 1
            if _is_quoted(tok):
                unq = _strip_quotes(tok)
                if unq in var_types:
                    return "slot", f"<SLOT:{var_types[unq]}>", None, pos + 1
                return "const", f"'{unq.lower()}'", None, pos + 1
            if tok in var_types:
                return "slot", f"<SLOT:{var_types[tok]}>", None, pos + 1
            if _is_number(tok):
                return "const", tok, None, pos + 1
            if pos + 2 < m and expr[pos + 1] == ".":
                col_n, al_n = _resolve_col(tok, expr[pos + 2], alias_map)
                return "col", col_n, al_n, pos + 3
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", tok) and tl not in SQL_KEYWORDS:
                return "col", tl, None, pos + 1
            return "other", tl, None, pos + 1

        while k < m:
            tl = expr[k].lower()
            if tl == "or":
                atoms.add("BOOL:OR")
                k += 1
                continue
            if tl == "and":
                k += 1
                continue
            if tl == "not":
                atoms.add("BOOL:NOT")
                if k + 1 < m and expr[k + 1].lower() == "exists" and k + 2 < m and expr[k + 2] == "(":
                    end_p = _find_matching_paren(expr, k + 2)
                    targ = _parse_select_atoms(expr[k + 3 : end_p], var_types, atoms, alias_map)
                    atoms.add(f"SUBQ:NOT_EXISTS({targ})")
                    k = end_p + 1
                    continue
                k += 1
                continue
            if tl == "exists" and k + 1 < m and expr[k + 1] == "(":
                end_p = _find_matching_paren(expr, k + 1)
                targ = _parse_select_atoms(expr[k + 2 : end_p], var_types, atoms, alias_map)
                atoms.add(f"SUBQ:EXISTS({targ})")
                k = end_p + 1
                continue
            if expr[k] == "(":
                end_p = _find_matching_paren(expr, k)
                inner = expr[k + 1 : end_p]
                if inner and inner[0].lower() == "select":
                    targ = _parse_select_atoms(inner, var_types, atoms, alias_map)
                    atoms.add(f"SUBQ:EXPR({targ})")
                else:
                    _parse_expr(inner, prefix_tag)
                k = end_p + 1
                continue

            l_kind, l_val, l_al, nxt = read_operand(k)
            if nxt >= m:
                k = nxt + 1
                continue
            op_tok = expr[nxt].lower()

            if op_tok == "is":
                if nxt + 1 < m and expr[nxt + 1].lower() == "not" and nxt + 2 < m and expr[nxt + 2].lower() == "null":
                    if l_kind in ("col", "agg"):
                        atoms.add(f"CONST:{l_val}:IS_NOT_NULL")
                    k = nxt + 3
                    continue
                if nxt + 1 < m and expr[nxt + 1].lower() == "null":
                    if l_kind in ("col", "agg"):
                        atoms.add(f"CONST:{l_val}:IS_NULL")
                    k = nxt + 2
                    continue

            neg_in = False
            op_pos = nxt
            if op_tok == "not" and nxt + 1 < m and expr[nxt + 1].lower() == "in":
                atoms.add("BOOL:NOT")
                neg_in = True
                op_pos = nxt + 1
                op_tok = "in"
            if op_tok == "in" and op_pos + 1 < m and expr[op_pos + 1] == "(":
                end_p = _find_matching_paren(expr, op_pos + 1)
                inner = expr[op_pos + 2 : end_p]
                tag = "NOT_IN" if neg_in else "IN"
                if inner and inner[0].lower() == "select":
                    targ = _parse_select_atoms(inner, var_types, atoms, alias_map)
                    atoms.add(f"SUBQ:{tag}({l_val}->{targ})")
                else:
                    vals = []
                    for item in _split_top_level(inner, ","):
                        if not item:
                            continue
                        t0 = item[0]
                        if _is_quoted(t0):
                            u = _strip_quotes(t0)
                            vals.append(f"<SLOT:{var_types[u]}>" if u in var_types else f"'{u.lower()}'")
                        elif t0 in var_types:
                            vals.append(f"<SLOT:{var_types[t0]}>")
                        else:
                            vals.append(t0.lower())
                    vals_s = ",".join(sorted(set(vals)))
                    kind_p = "SLOT" if "<SLOT:" in vals_s else "CONST"
                    atoms.add(f"{kind_p}:{l_val}:{tag}({vals_s})")
                k = end_p + 1
                continue

            if op_tok == "between":
                rk1, rv1, _, p1 = read_operand(nxt + 1)
                if p1 < m and expr[p1].lower() == "and":
                    rk2, rv2, _, p2 = read_operand(p1 + 1)
                    if l_kind in ("col", "agg"):
                        for rk, rv, cmp_op in ((rk1, rv1, ">="), (rk2, rv2, "<=")):
                            if rk == "slot":
                                atoms.add(f"SLOT:{l_val}{cmp_op}{rv}")
                            elif rk == "const":
                                atoms.add(f"CONST:{l_val}{cmp_op}{rv}")
                    k = p2
                    continue

            if op_tok in ("=", "!=", "<>", "<", "<=", ">", ">=", "like"):
                op_n = _norm_op(op_tok)
                if op_n == "!=":
                    atoms.add("BOOL:NOT")
                r_kind, r_val, r_al, p2 = read_operand(nxt + 1)
                if prefix_tag == "HAVING":
                    atoms.add(f"CLAUSE:HAVING:{l_val}{op_n}{r_val}")
                elif l_kind == "col" and r_kind == "col":
                    if op_n == "=":
                        a_s, b_s = sorted([l_val, r_val])
                        t_l, t_r = l_val.split(".")[0], r_val.split(".")[0]
                        if t_l == t_r and l_al and r_al and l_al != r_al:
                            atoms.add(f"SELF_JOIN:{a_s}={b_s}")
                        else:
                            atoms.add(f"JOIN:{a_s}={b_s}")
                    else:
                        atoms.add(f"COL_CMP:{l_val}{op_n}{r_val}")
                elif l_kind in ("col", "agg") and r_kind == "slot":
                    atoms.add(f"SLOT:{l_val}{op_n}{r_val}")
                elif l_kind == "slot" and r_kind in ("col", "agg"):
                    atoms.add(f"SLOT:{r_val}{FLIP_OP.get(op_n, op_n)}{l_val}")
                elif l_kind in ("col", "agg") and r_kind == "const":
                    atoms.add(f"CONST:{l_val}{op_n}{r_val}")
                elif l_kind == "const" and r_kind in ("col", "agg"):
                    atoms.add(f"CONST:{r_val}{FLIP_OP.get(op_n, op_n)}{l_val}")
                elif l_kind in ("col", "agg") and r_kind == "subq":
                    atoms.add(f"SUBQ:SCALAR({l_val}{op_n}{r_val})")
                elif l_kind == "subq" and r_kind in ("col", "agg"):
                    atoms.add(f"SUBQ:SCALAR({r_val}{FLIP_OP.get(op_n, op_n)}{l_val})")
                k = p2
                continue

            k = max(k + 1, nxt)

    # 2. Parse SELECT projections
    sel_toks = clauses.get("select", [])
    if sel_toks and sel_toks[0].lower() == "distinct":
        atoms.add("MOD:DISTINCT")
        sel_toks = sel_toks[1:]
    proj_targets: list[str] = []
    for item in _split_top_level(sel_toks, ","):
        if not item:
            continue
        if len(item) >= 2 and item[-2].lower() == "as":
            item = item[:-2]
        t0 = item[0].lower()
        if t0 in AGG_FUNCS and len(item) >= 3 and item[1] == "(":
            end_p = _find_matching_paren(item, 1)
            raw_inner = item[2:end_p]
            has_dist = any(x.lower() == "distinct" for x in raw_inner)
            inner = [x for x in raw_inner if x.lower() != "distinct"]
            if len(inner) >= 3 and inner[1] == ".":
                col_n, _ = _resolve_col(inner[0], inner[2], alias_map)
            elif inner:
                col_n = inner[0].lower()
            else:
                col_n = "*"
            fn_tag = f"{t0.upper()}_DISTINCT" if has_dist else t0.upper()
            targ = f"{fn_tag}({col_n})"
            atoms.add(f"PROJ_AGG:{targ}")
            proj_targets.append(targ)
        elif len(item) >= 3 and item[1] == ".":
            col_n, _ = _resolve_col(item[0], item[2], alias_map)
            atoms.add(f"PROJ:{col_n}")
            proj_targets.append(col_n)
        elif item:
            atoms.add(f"PROJ:{t0}")
            proj_targets.append(t0)

    # 3. Parse ON, WHERE, GROUP BY, HAVING, ORDER BY, LIMIT
    for chunk in on_expr_chunks:
        _parse_expr(chunk)
    _parse_expr(clauses.get("where", []))
    _parse_expr(clauses.get("having", []), prefix_tag="HAVING")

    gb = clauses.get("group_by", [])
    for item in _split_top_level(gb, ","):
        if len(item) >= 3 and item[1] == ".":
            col_n, _ = _resolve_col(item[0], item[2], alias_map)
            atoms.add(f"CLAUSE:GROUP_BY:{col_n}")
        elif item:
            atoms.add(f"CLAUSE:GROUP_BY:{item[0].lower()}")

    ob = clauses.get("order_by", [])
    for item in _split_top_level(ob, ","):
        if not item:
            continue
        direction = "asc"
        if item[-1].lower() in ("asc", "desc"):
            direction = item[-1].lower()
            item = item[:-1]
        if item and item[0].lower() in AGG_FUNCS and len(item) >= 3 and item[1] == "(":
            end_p = _find_matching_paren(item, 1)
            raw_inner = item[2:end_p]
            has_dist = any(x.lower() == "distinct" for x in raw_inner)
            inner = [x for x in raw_inner if x.lower() != "distinct"]
            if len(inner) >= 3 and inner[1] == ".":
                col_n, _ = _resolve_col(inner[0], inner[2], alias_map)
            elif inner:
                col_n = inner[0].lower()
            else:
                col_n = "*"
            fn_tag = f"{item[0].upper()}_DISTINCT" if has_dist else item[0].upper()
            atoms.add(f"CLAUSE:ORDER_BY:{fn_tag}({col_n}):{direction}")
        elif len(item) >= 3 and item[1] == ".":
            col_n, _ = _resolve_col(item[0], item[2], alias_map)
            atoms.add(f"CLAUSE:ORDER_BY:{col_n}:{direction}")
        elif item:
            atoms.add(f"CLAUSE:ORDER_BY:{item[0].lower()}:{direction}")

    if "limit" in clauses and clauses["limit"]:
        atoms.add("CLAUSE:LIMIT")

    return ",".join(sorted(set(proj_targets))) if proj_targets else "row"


def extract_conventions(sql_template: str, var_types: dict[str, str]) -> frozenset[str]:
    """Extract canonical alias-invariant, join-order-invariant convention atom set C(q)."""
    toks = tokenize_sql(sql_template)
    atoms: set[str] = set()
    _parse_select_atoms(toks, var_types, atoms)
    return frozenset(atoms)


def substitute_text_variables(text: str, values: dict[str, str]) -> str:
    """Realize templatized question text into plain natural language (longest-key-first)."""
    if not values:
        return text
    out = text
    for key in sorted(values.keys(), key=lambda k: (-len(k), k)):
        val = str(values[key])
        out = re.sub(rf"\b{re.escape(key)}\b", lambda _m, v=val: v, out)
    return out


def substitute_variables(template: str, values: dict[str, str]) -> str:
    """Substitute variable keys into SQL longest-key-first, escaping quotes inside strings."""
    if not values:
        return template
    out = template
    for key in sorted(values.keys(), key=lambda k: (-len(k), k)):
        val = str(values[key])
        dq_val = val.replace('"', '""')
        sq_val = val.replace("'", "''")
        out = out.replace(f'"{key}"', f'"{dq_val}"')
        out = out.replace(f"'{key}'", f"'{sq_val}'")
        out = re.sub(rf"\b{re.escape(key)}\b", lambda _m, v=val: v, out)
    return out


def _normalize_cell(v: Any) -> Any:
    if v is None:
        return None
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (int, float)):
        if math.isfinite(float(v)):
            return round(float(v), 6)
        return str(v)
    s = str(v).strip().lower()
    try:
        fv = float(s)
        if math.isfinite(fv):
            return round(fv, 6)
    except ValueError:
        pass
    return s


def _has_order_and_limit(sql: str) -> bool:
    low = sql.lower()
    return ("order by" in low) and ("limit" in low)


def execute_sql_readonly_status(
    con: sqlite3.Connection,
    sql: str,
    *,
    step_limit: int = SQLITE_STEP_LIMIT,
) -> tuple[str, list[tuple[Any, ...]]]:
    """Execute SQL query read-only with hard VM instruction cap.

    Returns (status, normalized_rows) where status in {'ok', 'interrupted', 'error'}.
    An interrupted or errored query is never turned into an empty result.
    """
    steps = [0]
    hit_limit = [False]

    def progress() -> int:
        steps[0] += SQLITE_PROGRESS_INTERVAL
        if steps[0] > step_limit:
            hit_limit[0] = True
            return 1
        return 0

    con.set_progress_handler(progress, SQLITE_PROGRESS_INTERVAL)
    try:
        cur = con.execute(sql)
        rows = [tuple(_normalize_cell(c) for c in row) for row in cur.fetchall()]
        return "ok", rows
    except sqlite3.Error:
        return ("interrupted" if hit_limit[0] else "error"), []
    finally:
        con.set_progress_handler(None, 0)


def execute_sql_readonly(
    con: sqlite3.Connection,
    sql: str,
    *,
    step_limit: int = SQLITE_STEP_LIMIT,
) -> tuple[bool, list[tuple[Any, ...]]]:
    """Execute SQL query read-only with hard VM instruction cap. Returns (ok, normalized_rows)."""
    status, rows = execute_sql_readonly_status(con, sql, step_limit=step_limit)
    return (status == "ok"), rows


def results_match_set(
    pred_rows: list[tuple[Any, ...]],
    ref_rows: list[tuple[Any, ...]],
    *,
    ordered: bool,
) -> bool:
    """Compare normalized SQL execution results as row sets (or ordered sequences for ORDER BY ... LIMIT)."""
    if ordered:
        return pred_rows == ref_rows
    return frozenset(pred_rows) == frozenset(ref_rows)


def build_train_slot_lexicon(
    train_items: list[dict[str, Any]],
    *,
    min_precision: float = 0.5,
) -> list[tuple[str, str, str]]:
    """Build strictly train-only precision-filtered `(value_lower, canonical_cased_value, slot_type)`.

    A candidate string is kept only if it actually appears as a whole word in realized train text
    and is a declared slot value in at least `min_precision` of the train questions where it occurs.
    """
    val_type_counts: dict[str, Counter[str]] = defaultdict(Counter)
    val_case_counts: dict[str, Counter[str]] = defaultdict(Counter)
    pos_counts: Counter[str] = Counter()
    texts_low = [it["realized_text"].lower() for it in train_items]

    for it, t_low in zip(train_items, texts_low):
        vtypes = it["var_types"]
        seen_in_sent: set[str] = set()
        for k, v in it["variables"].items():
            v_orig = str(v).strip()
            v_low = v_orig.lower()
            if not v_low:
                continue
            v_type = vtypes.get(k, re.sub(r"\d+$", "", k))
            val_type_counts[v_low][v_type] += 1
            val_case_counts[v_low][v_orig] += 1
            if v_low not in seen_in_sent:
                if re.search(rf"(?<![a-z0-9]){re.escape(v_low)}(?![a-z0-9])", t_low):
                    pos_counts[v_low] += 1
                    seen_in_sent.add(v_low)

    cand_list = sorted(pos_counts.keys(), key=lambda s: (-len(s), s))
    if not cand_list:
        return []
    occ_counts: Counter[str] = Counter()
    tok_to_sents: dict[str, list[int]] = defaultdict(list)
    word_re = re.compile(r"[a-z0-9]+")
    for idx_s, t_low in enumerate(texts_low):
        for w in set(word_re.findall(t_low)):
            tok_to_sents[w].append(idx_s)

    for v_low in cand_list:
        toks = word_re.findall(v_low)
        if not toks:
            continue
        pat = re.compile(rf"(?<![a-z0-9]){re.escape(v_low)}(?![a-z0-9])")
        lists = sorted((tok_to_sents.get(t, []) for t in set(toks)), key=len)
        cand_ids = lists[0]
        if len(lists) > 1:
            s_ids = set(cand_ids)
            for lst in lists[1:]:
                s_ids.intersection_update(lst)
            cand_ids = list(s_ids)
        occ = 0
        for idx_s in cand_ids:
            if pat.search(texts_low[idx_s]):
                occ += 1
        occ_counts[v_low] = occ

    entries: list[tuple[str, str, str]] = []
    for v_low in cand_list:
        occ = occ_counts[v_low]
        if occ == 0:
            continue
        if (pos_counts[v_low] / float(occ)) < min_precision:
            continue
        best_type = sorted(val_type_counts[v_low].items(), key=lambda x: (-x[1], x[0]))[0][0]
        best_orig = sorted(val_case_counts[v_low].items(), key=lambda x: (-x[1], x[0]))[0][0]
        entries.append((v_low, best_orig, best_type))
    entries.sort(key=lambda x: (-len(x[0]), x[0]))
    return entries


def compile_slot_lexicon_regex(
    lexicon: list[tuple[str, str, str]],
) -> tuple[re.Pattern[str] | None, dict[str, tuple[str, str]]]:
    """Compile a single longest-first alternating regex for fast left-to-right slot extraction."""
    if not lexicon:
        return None, {}
    lookup = {v_low: (v_orig, v_type) for v_low, v_orig, v_type in lexicon}
    alt = "|".join(re.escape(v_low) for v_low, _, _ in lexicon)
    pat = re.compile(rf"(?<![a-z0-9])(?:{alt})(?![a-z0-9])")
    return pat, lookup


def extract_slots_train_lexicon(
    text: str,
    lexicon: list[tuple[str, str, str]],
    *,
    compiled: tuple[re.Pattern[str] | None, dict[str, tuple[str, str]]] | None = None,
) -> tuple[str, dict[str, list[str]]]:
    """Delexicalize question text in left-to-right order using strictly train-only lexicon."""
    low = text.lower()
    found: dict[str, list[str]] = defaultdict(list)
    pat, lookup = compiled if compiled is not None else compile_slot_lexicon_regex(lexicon)
    if pat is None:
        return low, found

    pieces: list[str] = []
    last_end = 0
    for m in pat.finditer(low):
        v_orig, v_type = lookup[m.group(0)]
        pieces.append(low[last_end : m.start()])
        pieces.append(f"<SLOT:{v_type}>")
        found[v_type].append(v_orig)
        last_end = m.end()
    pieces.append(low[last_end:])
    return "".join(pieces), found


def fill_template_with_slots(
    sql_template: str,
    tmpl_var_types: dict[str, str],
    tmpl_explicit_keys: frozenset[str],
    tmpl_default_by_key: dict[str, str],
    extracted_by_type: dict[str, list[str]],
    default_by_type: dict[str, str],
) -> str:
    """Map extracted slot values by type onto a retrieved SQL template's variable keys.

    Explicit keys (keys that appeared in the template's text in train) consume extracted text slots
    in left-to-right order; SQL-only implicit keys fall back to the train template's mode value.
    """
    used_idx: Counter[str] = Counter()
    mapping: dict[str, str] = {}
    # Fill explicit text-anchored keys first, then SQL-only implicit keys
    explicit_sorted = sorted(k for k in tmpl_var_types if k in tmpl_explicit_keys)
    implicit_sorted = sorted(k for k in tmpl_var_types if k not in tmpl_explicit_keys)
    for k in explicit_sorted:
        vtype = tmpl_var_types[k]
        vals = extracted_by_type.get(vtype, [])
        if vals:
            idx = used_idx[vtype]
            mapping[k] = vals[min(idx, len(vals) - 1)]
            used_idx[vtype] += 1
        elif k in tmpl_default_by_key:
            mapping[k] = tmpl_default_by_key[k]
        elif vtype in default_by_type:
            mapping[k] = default_by_type[vtype]
    for k in implicit_sorted:
        vtype = tmpl_var_types[k]
        vals = extracted_by_type.get(vtype, [])
        if k in tmpl_default_by_key:
            mapping[k] = tmpl_default_by_key[k]
        elif vals:
            idx = used_idx[vtype]
            mapping[k] = vals[min(idx, len(vals) - 1)]
            used_idx[vtype] += 1
        elif vtype in default_by_type:
            mapping[k] = default_by_type[vtype]
    return substitute_variables(sql_template, mapping)


def assemble_sql_from_atoms(
    pred_atoms: set[str],
    extracted_by_type: dict[str, list[str]],
    default_by_type: dict[str, str],
) -> str | None:
    """Deterministic query builder assembling SQL directly from predicted convention atoms."""
    projs: list[str] = []
    tables: set[str] = set()
    wheres: list[str] = []
    order_bys: list[str] = []
    group_bys: list[str] = []
    distinct = "MOD:DISTINCT" in pred_atoms
    has_limit = "CLAUSE:LIMIT" in pred_atoms
    used_slot: Counter[str] = Counter()

    for a in sorted(pred_atoms):
        if a.startswith("PROJ:"):
            c = a[5:]
            projs.append(c)
            if "." in c:
                tables.add(c.split(".")[0])
        elif a.startswith("PROJ_AGG:"):
            c = a[9:]
            m = re.match(r"^([A-Z]+)_DISTINCT\((.+)\)$", c)
            if m:
                sql_agg = f"{m.group(1)}(DISTINCT {m.group(2)})"
            else:
                sql_agg = c
            projs.append(sql_agg)
            mt = re.search(r"\((?:DISTINCT\s+)?([a-z_]+)\.[a-z_]+\)", sql_agg)
            if mt:
                tables.add(mt.group(1))
        elif a.startswith("JOIN:"):
            edge = a[5:]
            lhs, rhs = edge.split("=", 1)
            tables.add(lhs.split(".")[0])
            tables.add(rhs.split(".")[0])
            wheres.append(f"{lhs} = {rhs}")
        elif a.startswith("CONST:"):
            body = a[6:]
            if body.endswith(":IS_NULL"):
                col = body[:-8]
                wheres.append(f"{col} IS NULL")
                if "." in col:
                    tables.add(col.split(".")[0])
            elif body.endswith(":IS_NOT_NULL"):
                col = body[:-12]
                wheres.append(f"{col} IS NOT NULL")
                if "." in col:
                    tables.add(col.split(".")[0])
            else:
                m = re.match(r"^([a-z_]+\.[a-z_]+)(<=|>=|!=|=|<|>|like)(.+)$", body)
                if m:
                    col, op, lit = m.group(1), m.group(2), m.group(3)
                    tables.add(col.split(".")[0])
                    if lit.startswith("'") and lit.endswith("'") and op in ("=", "!=", "like"):
                        wheres.append(f"{col} {op} {lit} COLLATE NOCASE")
                    else:
                        wheres.append(f"{col} {op} {lit}")
        elif a.startswith("SLOT:"):
            body = a[5:]
            m = re.match(r"^([a-z_]+\.[a-z_]+)(<=|>=|!=|=|<|>|like)<SLOT:([^>]+)>$", body)
            if m:
                col, op, vtype = m.group(1), m.group(2), m.group(3)
                tables.add(col.split(".")[0])
                vals = extracted_by_type.get(vtype, [])
                if vals:
                    val = vals[min(used_slot[vtype], len(vals) - 1)]
                    used_slot[vtype] += 1
                elif vtype in default_by_type:
                    val = default_by_type[vtype]
                else:
                    return None
                if _is_number(val):
                    wheres.append(f"{col} {op} {val}")
                else:
                    sq = val.replace("'", "''")
                    if op in ("=", "!=", "like"):
                        wheres.append(f"{col} {op} '{sq}' COLLATE NOCASE")
                    else:
                        wheres.append(f"{col} {op} '{sq}'")
        elif a.startswith("CLAUSE:GROUP_BY:"):
            col = a[16:]
            group_bys.append(col)
            if "." in col:
                tables.add(col.split(".")[0])
        elif a.startswith("CLAUSE:ORDER_BY:"):
            rest = a[16:]
            parts = rest.rsplit(":", 1)
            if len(parts) == 2:
                col, direction = parts
                order_bys.append(f"{col} {direction.upper()}")
                if "." in col:
                    tables.add(col.split(".")[0])

    if not projs or not tables:
        return None
    if any(a.startswith(("SUBQ:", "SETOP:", "SELF_JOIN:", "BOOL:OR")) for a in pred_atoms):
        return None

    sel = "SELECT DISTINCT " if distinct else "SELECT "
    sql = sel + ", ".join(projs) + " FROM " + ", ".join(sorted(tables))
    if wheres:
        sql += " WHERE " + " AND ".join(wheres)
    if group_bys:
        sql += " GROUP BY " + ", ".join(group_bys)
    if order_bys:
        sql += " ORDER BY " + ", ".join(order_bys)
    if has_limit:
        sql += " LIMIT 1"
    return sql


def fit_and_predict_rivals(
    train_items: list[dict[str, Any]],
    query_texts: list[str],
    con: sqlite3.Connection,
) -> dict[str, list[tuple[str, frozenset[str], bool]]]:
    """Fit both cheap rivals strictly on `train_items` and predict SQL on plain `query_texts`.

    Structural privacy guarantee: receives ONLY plain realized question strings for evaluation;
    never receives dev variables, group IDs, or reference SQL.

    Returns dict mapping rival name -> list of `(pred_sql, pred_conventions, direct_assembled)`.
    """
    n_q = len(query_texts)
    lexicon = build_train_slot_lexicon(train_items)
    compiled_lex = compile_slot_lexicon_regex(lexicon)

    # Train-only default values per slot type and per (group, variable_key)
    type_vals: dict[str, Counter[str]] = defaultdict(Counter)
    group_key_vals: dict[int, dict[str, Counter[str]]] = defaultdict(lambda: defaultdict(Counter))
    for ti in train_items:
        gid = ti["group"]
        for k, v in ti["variables"].items():
            vt = ti["var_types"].get(k, re.sub(r"\d+$", "", k))
            sv = str(v)
            type_vals[vt][sv] += 1
            group_key_vals[gid][k][sv] += 1
    default_by_type = {vt: cnt.most_common(1)[0][0] for vt, cnt in type_vals.items()}
    group_default_by_key = {
        gid: {k: cnt.most_common(1)[0][0] for k, cnt in kmap.items()}
        for gid, kmap in group_key_vals.items()
    }

    # Train-only recurring atoms (frequency >= 2 independent train groups)
    tr_group_atoms: dict[int, set[str]] = defaultdict(set)
    for ti in train_items:
        tr_group_atoms[ti["group"]].update(ti["primary_conventions"])
    tr_freq: Counter[str] = Counter()
    for aset in tr_group_atoms.values():
        for a in aset:
            tr_freq[a] += 1
    atom_list = sorted(a for a, cnt in tr_freq.items() if cnt >= 2)

    train_delex = [
        extract_slots_train_lexicon(ti["realized_text"], lexicon, compiled=compiled_lex)[0]
        for ti in train_items
    ]
    vec = TfidfVectorizer(lowercase=True, ngram_range=(1, 2), min_df=1, sublinear_tf=True)
    x_tr = vec.fit_transform(train_delex)

    q_delex: list[str] = []
    q_slots: list[dict[str, list[str]]] = []
    for text in query_texts:
        masked, sl = extract_slots_train_lexicon(text, lexicon, compiled=compiled_lex)
        q_delex.append(masked)
        q_slots.append(sl)

    x_q = vec.transform(q_delex)
    sim = np.asarray((x_q @ x_tr.T).toarray(), dtype=np.float64)
    require(bool(np.all(np.isfinite(sim))), "non-finite TF-IDF cosine similarity")

    # Rival 1: Nearest-neighbor template matcher with explicit-slot-type compatibility
    nn_preds: list[tuple[str, frozenset[str], bool]] = []
    for idx_q in range(n_q):
        sim_row = sim[idx_q]
        slots_by_type = q_slots[idx_q]
        best_compat_i = -1
        best_compat_s = -1.0
        for idx_t, ti in enumerate(train_items):
            sc = float(sim_row[idx_t])
            if sc <= best_compat_s:
                continue
            req = ti["req_explicit_slot_counts"]
            if all(len(slots_by_type.get(vt, ())) >= cnt for vt, cnt in req.items()):
                best_compat_s = sc
                best_compat_i = idx_t
        best_ti = train_items[best_compat_i] if best_compat_i >= 0 else train_items[int(np.argmax(sim_row))]
        pred_sql = fill_template_with_slots(
            best_ti["primary_sql"],
            best_ti["var_types"],
            best_ti["explicit_keys"],
            group_default_by_key.get(best_ti["group"], {}),
            slots_by_type,
            default_by_type,
        )
        nn_preds.append((pred_sql, best_ti["primary_conventions"], False))

    # Rival 2: Per-convention classifier + deterministic query builder (with template fallback)
    unique_templates: list[dict[str, Any]] = []
    seen_gids: set[int] = set()
    for ti in train_items:
        if ti["group"] not in seen_gids:
            seen_gids.add(ti["group"])
            unique_templates.append(ti)

    clf_preds: list[tuple[str, frozenset[str], bool]] = []
    if atom_list:
        probs_q = np.zeros((n_q, len(atom_list)), dtype=np.float64)
        for j, atom in enumerate(atom_list):
            y_tr = np.array([1 if atom in ti["primary_conventions"] else 0 for ti in train_items], dtype=np.int64)
            if y_tr.min() == y_tr.max():
                probs_q[:, j] = float(y_tr[0])
            else:
                clf = LogisticRegression(C=2.0, max_iter=500, solver="liblinear")
                clf.fit(x_tr, y_tr)
                probs_q[:, j] = clf.predict_proba(x_q)[:, 1]
        require(bool(np.all(np.isfinite(probs_q))), "non-finite classifier probabilities")

        atom_to_idx = {a: j for j, a in enumerate(atom_list)}
        tmpl_mat = np.zeros((len(unique_templates), len(atom_list)), dtype=np.float64)
        for r_i, ut in enumerate(unique_templates):
            for a in ut["primary_conventions"]:
                if a in atom_to_idx:
                    tmpl_mat[r_i, atom_to_idx[a]] = 1.0

        log_p = np.log(np.clip(probs_q, 1e-6, 1.0 - 1e-6))
        log_1mp = np.log(np.clip(1.0 - probs_q, 1e-6, 1.0 - 1e-6))
        tmpl_csr = sparse.csr_matrix(tmpl_mat)
        delta = log_p - log_1mp
        base = np.sum(log_1mp, axis=1, keepdims=True)
        tmpl_scores = base + np.asarray((tmpl_csr @ delta.T).T, dtype=np.float64)
        require(bool(np.all(np.isfinite(tmpl_scores))), "non-finite template log-likelihood scores")

        for idx_q in range(n_q):
            pred_atoms = {atom_list[j] for j in range(len(atom_list)) if probs_q[idx_q, j] >= 0.5}
            built_sql = assemble_sql_from_atoms(pred_atoms, q_slots[idx_q], default_by_type)
            use_direct = False
            if built_sql is not None:
                try:
                    con.execute("EXPLAIN QUERY PLAN " + built_sql).fetchall()
                    use_direct = True
                except sqlite3.Error:
                    use_direct = False
            if use_direct and built_sql is not None:
                clf_preds.append((built_sql, frozenset(pred_atoms), True))
            else:
                best_ut = unique_templates[int(np.argmax(tmpl_scores[idx_q]))]
                fb_sql = fill_template_with_slots(
                    best_ut["primary_sql"],
                    best_ut["var_types"],
                    best_ut["explicit_keys"],
                    group_default_by_key.get(best_ut["group"], {}),
                    q_slots[idx_q],
                    default_by_type,
                )
                clf_preds.append((fb_sql, best_ut["primary_conventions"], False))
    else:
        clf_preds = list(nn_preds)

    return {"nn_template": nn_preds, "conv_classifier": clf_preds}


def score_predictions(
    preds: list[tuple[str, frozenset[str], bool]],
    eval_items: list[dict[str, Any]],
    gate1_set: set[int],
    con: sqlite3.Connection,
) -> dict[str, int]:
    """Score predictions against official sql[0] (reporting with/without empty refs and variant side figure)."""
    require(len(preds) == len(eval_items), "prediction count mismatch")
    correct_without_empty = 0
    correct_with_empty_raw = 0
    correct_with_empty_conv = 0
    g1_without_empty = 0
    g1_with_empty_raw = 0
    g1_with_empty_conv = 0
    variant_only_side = 0
    direct_assembled_valid = 0
    exec_ok_count = 0

    for idx_e, (pred_sql, pred_c, is_direct) in enumerate(preds):
        eit = eval_items[idx_e]
        ok, pred_rows = execute_sql_readonly(con, pred_sql)
        if not ok:
            continue
        exec_ok_count += 1
        if is_direct:
            direct_assembled_valid += 1

        ref_c, ref_rows, ordered = eit["first_ref"]
        is_empty_ref = len(ref_rows) == 0
        raw_match = results_match_set(pred_rows, ref_rows, ordered=ordered)
        in_g1 = idx_e in gate1_set

        if not is_empty_ref:
            if raw_match:
                correct_without_empty += 1
                correct_with_empty_raw += 1
                correct_with_empty_conv += 1
                if in_g1:
                    g1_without_empty += 1
                    g1_with_empty_raw += 1
                    g1_with_empty_conv += 1
        else:
            if raw_match:
                correct_with_empty_raw += 1
                if in_g1:
                    g1_with_empty_raw += 1
                if pred_c == ref_c:
                    correct_with_empty_conv += 1
                    if in_g1:
                        g1_with_empty_conv += 1

        # Variant-only side figure: only when official first query did NOT match
        if not raw_match:
            for _, v_rows, v_ord in eit["variant_refs"]:
                if len(v_rows) > 0 and results_match_set(pred_rows, v_rows, ordered=v_ord):
                    variant_only_side += 1
                    break

    n_eval = len(eval_items)
    n_nonempty = sum(1 for eit in eval_items if len(eit["first_ref"][1]) > 0)
    n_g1 = len(gate1_set)
    return {
        "executable_predictions": exec_ok_count,
        "direct_assembled_valid": direct_assembled_valid,
        "correct_without_empty_refs": correct_without_empty,
        "misses_without_empty_refs": n_nonempty - correct_without_empty,
        "correct_with_empty_refs": correct_with_empty_raw,
        "misses_with_empty_refs": n_eval - correct_with_empty_raw,
        "correct_with_empty_convention_guarded": correct_with_empty_conv,
        "on_gate1_without_empty_refs": g1_without_empty,
        "on_gate1_with_empty_refs": g1_with_empty_raw,
        "on_gate1_with_empty_convention_guarded": g1_with_empty_conv,
        "remaining_gate1_without_empty_refs": n_g1 - g1_without_empty,
        "remaining_gate1_with_empty_refs": n_g1 - g1_with_empty_raw,
        "variant_only_match_side": variant_only_side,
    }


def select_strongest_rival_on_train(
    train_items: list[dict[str, Any]],
    con: sqlite3.Connection,
) -> tuple[str, dict[str, int]]:
    """Choose the single strongest rival strictly on a deterministic 90/10 train-only split."""
    if len(train_items) < 10:
        return "nn_template", {"inner_val_executable": 0, "nn_template_val": 0, "conv_classifier_val": 0}

    inner_tr: list[dict[str, Any]] = []
    inner_val_raw: list[dict[str, Any]] = []
    for idx, ti in enumerate(train_items):
        if idx % 10 == 0:
            inner_val_raw.append(ti)
        else:
            inner_tr.append(ti)
    if not inner_tr or not inner_val_raw:
        return "nn_template", {"inner_val_executable": 0, "nn_template_val": 0, "conv_classifier_val": 0}

    val_eval: list[dict[str, Any]] = []
    val_texts: list[str] = []
    for ti in inner_val_raw:
        q0 = substitute_variables(ti["primary_sql"], ti["variables"])
        ok, rows = execute_sql_readonly(con, q0)
        if not ok:
            continue
        val_eval.append({
            "first_ref": (ti["primary_conventions"], rows, _has_order_and_limit(q0)),
            "variant_refs": [],
        })
        val_texts.append(ti["realized_text"])

    if not val_eval:
        return "nn_template", {"inner_val_executable": 0, "nn_template_val": 0, "conv_classifier_val": 0}

    preds = fit_and_predict_rivals(inner_tr, val_texts, con)
    s_nn = score_predictions(preds["nn_template"], val_eval, set(), con)
    s_clf = score_predictions(preds["conv_classifier"], val_eval, set(), con)
    # Compare on primary non-empty sensitivity score, breaking ties by with-empty total, then nn_template
    nn_key = (s_nn["correct_without_empty_refs"], s_nn["correct_with_empty_refs"])
    clf_key = (s_clf["correct_without_empty_refs"], s_clf["correct_with_empty_refs"])
    chosen = "nn_template" if nn_key >= clf_key else "conv_classifier"
    return chosen, {
        "inner_val_executable": len(val_eval),
        "nn_template_val_without_empty": s_nn["correct_without_empty_refs"],
        "nn_template_val_with_empty": s_nn["correct_with_empty_refs"],
        "conv_classifier_val_without_empty": s_clf["correct_without_empty_refs"],
        "conv_classifier_val_with_empty": s_clf["correct_with_empty_refs"],
    }


def greedy_train_cover(train_items: list[dict[str, Any]], universe: set[str]) -> list[dict[str, Any]]:
    """Greedy minimum set of train examples covering every convention atom in `universe` (zero dev peek)."""
    uncovered = set(universe)
    selected: list[dict[str, Any]] = []
    used: set[int] = set()
    item_atoms = [it["primary_conventions"] & universe for it in train_items]
    item_len = [len((it["realized_text"] + "\n" + it["primary_sql"]).encode("utf-8")) for it in train_items]

    while uncovered:
        best_i = -1
        best_gain = 0
        best_len = 10**9
        for i in range(len(train_items)):
            if i in used:
                continue
            gain = len(item_atoms[i] & uncovered)
            if gain > best_gain or (gain == best_gain and gain > 0 and item_len[i] < best_len):
                best_gain = gain
                best_len = item_len[i]
                best_i = i
        if best_i < 0 or best_gain == 0:
            break
        used.add(best_i)
        selected.append(train_items[best_i])
        uncovered -= item_atoms[best_i]
    return selected


def run_atis_supply_count(
    train_json_path: Path,
    dev_json_path: Path,
    sqlite_path: Path,
    *,
    verify_sha256: bool = True,
    expected_dev_sha256: str | None = None,
) -> dict[str, Any]:
    """Execute Gates 1, 2, and 3 in one pass and return strictly aggregate totals."""
    t0 = time.perf_counter()
    require(train_json_path.is_file(), f"missing train JSON: {train_json_path}")
    require(dev_json_path.is_file(), f"missing dev JSON: {dev_json_path}")
    require(sqlite_path.is_file(), f"missing SQLite database: {sqlite_path}")

    train_bytes = train_json_path.read_bytes()
    dev_bytes = dev_json_path.read_bytes()
    sqlite_bytes = sqlite_path.read_bytes()
    train_sha = hashlib.sha256(train_bytes).hexdigest()
    dev_sha = hashlib.sha256(dev_bytes).hexdigest()
    sqlite_sha = hashlib.sha256(sqlite_bytes).hexdigest()
    require(train_sha != dev_sha, "train JSON and dev JSON must be distinct files")
    if verify_sha256:
        require(train_sha == EXPECTED_TRAIN_SHA256, f"atis.train.json SHA-256 mismatch: {train_sha}")
        require(sqlite_sha == EXPECTED_SQLITE_SHA256, f"atis.sqlite SHA-256 mismatch: {sqlite_sha}")
    if expected_dev_sha256 is not None:
        require(dev_sha == expected_dev_sha256, f"dev JSON SHA-256 mismatch: {dev_sha}")

    train_groups_raw = json.loads(train_bytes.decode("utf-8"))
    dev_groups_raw = json.loads(dev_bytes.decode("utf-8"))
    require(isinstance(train_groups_raw, list) and len(train_groups_raw) > 0, "train JSON must be a non-empty list")
    require(isinstance(dev_groups_raw, list) and len(dev_groups_raw) > 0, "dev JSON must be a non-empty list")

    con = sqlite3.connect(f"file:{sqlite_path}?mode=ro", uri=True)
    try:
        schema_ddl = "\n".join(
            row[0] for row in con.execute("SELECT sql FROM sqlite_master WHERE type='table' AND sql IS NOT NULL ORDER BY name")
        )

        # 1. Load train groups (official answer = sql[0]; validated read-only via EXPLAIN QUERY PLAN)
        train_items: list[dict[str, Any]] = []
        train_group_ids: set[int] = set()
        train_group_atoms_first: dict[int, set[str]] = defaultdict(set)
        train_full_sets_first: set[frozenset[str]] = set()
        train_group_atoms_all: dict[int, set[str]] = defaultdict(set)
        train_full_sets_all: set[frozenset[str]] = set()

        for grp in train_groups_raw:
            gid = int(grp["group"])
            sql_list = list(grp["sql"])
            require(len(sql_list) > 0, "train group has empty sql list")
            vtypes = {str(v["name"]): str(v["type"]) for v in grp.get("variables", [])}
            sents_parsed: list[tuple[str, str, dict[str, str]]] = []
            for sent in grp["sentences"]:
                split = sent.get("question-split")
                require(split == "train", f"unexpected question-split {split!r} in train JSON")
                raw_text = str(sent["text"])
                svars = {str(k): str(v) for k, v in sent.get("variables", {}).items()}
                realized = substitute_text_variables(raw_text, svars).lower()
                sents_parsed.append((raw_text, realized, svars))
            if not sents_parsed:
                continue

            # Validate official first query sql[0]
            q0 = sql_list[0]
            q0_valid = False
            for _, _, svars in sents_parsed:
                try:
                    con.execute("EXPLAIN QUERY PLAN " + substitute_variables(q0, svars)).fetchall()
                    q0_valid = True
                    break
                except sqlite3.Error:
                    continue
            if not q0_valid:
                continue

            c0 = extract_conventions(q0, vtypes)
            train_group_ids.add(gid)
            train_group_atoms_first[gid].update(c0)
            train_full_sets_first.add(c0)

            # Side: all valid variants
            for q_alt in sql_list:
                for _, _, svars in sents_parsed:
                    try:
                        con.execute("EXPLAIN QUERY PLAN " + substitute_variables(q_alt, svars)).fetchall()
                        ca = extract_conventions(q_alt, vtypes)
                        train_group_atoms_all[gid].update(ca)
                        train_full_sets_all.add(ca)
                        break
                    except sqlite3.Error:
                        continue

            # Determine which variable keys appear explicitly in this group's text
            explicit_keys: set[str] = set()
            for raw_t, real_t, svars in sents_parsed:
                real_low = real_t.lower()
                for k, v in svars.items():
                    if re.search(rf"\b{re.escape(k)}\b", raw_t):
                        explicit_keys.add(k)
                    elif str(v).strip() and re.search(rf"(?<![a-z0-9]){re.escape(str(v).strip().lower())}(?![a-z0-9])", real_low):
                        explicit_keys.add(k)
            explicit_keys_f = frozenset(explicit_keys)
            req_explicit_slot_counts = Counter(vtypes[k] for k in explicit_keys_f if k in vtypes)

            for _, realized, svars in sents_parsed:
                train_items.append({
                    "group": gid,
                    "realized_text": realized,
                    "variables": svars,
                    "var_types": vtypes,
                    "explicit_keys": explicit_keys_f,
                    "req_explicit_slot_counts": req_explicit_slot_counts,
                    "primary_sql": q0,
                    "primary_conventions": c0,
                })

        # 2. Load dev groups and execute official first query sql[0] (variants recorded only as side figures)
        dev_eval_items: list[dict[str, Any]] = []
        dev_texts: list[str] = []
        dev_interrupted = 0
        dev_sql_error = 0
        dev_empty_ref = 0

        for grp in dev_groups_raw:
            gid = int(grp["group"])
            sql_list = list(grp["sql"])
            require(len(sql_list) > 0, "dev group has empty sql list")
            vtypes = {str(v["name"]): str(v["type"]) for v in grp.get("variables", [])}
            q0 = sql_list[0]
            c0 = extract_conventions(q0, vtypes)
            alt_convs = [(qa, extract_conventions(qa, vtypes)) for qa in sql_list[1:]]

            for sent in grp["sentences"]:
                split = sent.get("question-split")
                require(split == "dev", f"unexpected question-split {split!r} in dev JSON")
                raw_text = str(sent["text"])
                svars = {str(k): str(v) for k, v in sent.get("variables", {}).items()}
                realized = substitute_text_variables(raw_text, svars).lower()

                q0_filled = substitute_variables(q0, svars)
                st0, rows0 = execute_sql_readonly_status(con, q0_filled)
                if st0 != "ok":
                    if st0 == "interrupted":
                        dev_interrupted += 1
                    else:
                        dev_sql_error += 1
                    continue
                if len(rows0) == 0:
                    dev_empty_ref += 1

                variant_refs: list[tuple[frozenset[str], list[tuple[Any, ...]], bool]] = []
                for qa, ca in alt_convs:
                    qa_filled = substitute_variables(qa, svars)
                    oka, rowsa = execute_sql_readonly(con, qa_filled)
                    if oka:
                        variant_refs.append((ca, rowsa, _has_order_and_limit(qa_filled)))

                dev_eval_items.append({
                    "group": gid,
                    "first_ref": (c0, rows0, _has_order_and_limit(q0_filled)),
                    "variant_refs": variant_refs,
                })
                dev_texts.append(realized)

        dev_unexecutable = dev_interrupted + dev_sql_error

        require(len(train_items) > 0, "no train questions found")
        n_dev = len(dev_eval_items)
        require(n_dev > 0, "no executable dev questions found")
        n_dev_nonempty = n_dev - dev_empty_ref
        g_target = math.ceil(0.05 * n_dev)

        # Gate 1: New combinations (official first query sql[0])
        train_group_freq: Counter[str] = Counter()
        for aset in train_group_atoms_first.values():
            for a in aset:
                train_group_freq[a] += 1
        recurring_atoms = {a for a, cnt in train_group_freq.items() if cnt >= 2}

        train_group_freq_all: Counter[str] = Counter()
        for aset in train_group_atoms_all.values():
            for a in aset:
                train_group_freq_all[a] += 1
        recurring_atoms_all = {a for a, cnt in train_group_freq_all.items() if cnt >= 2}

        gate1_indices: list[int] = []
        template_novel_count = 0
        unseen_full_set_first = 0
        unseen_with_rare_atom = 0
        side_gate1_all_variants = 0

        for idx_d, dit in enumerate(dev_eval_items):
            if dit["group"] not in train_group_ids:
                template_novel_count += 1
            c0 = dit["first_ref"][0]
            if c0 not in train_full_sets_first:
                unseen_full_set_first += 1
                if c0 and all(a in recurring_atoms for a in c0):
                    gate1_indices.append(idx_d)
                else:
                    unseen_with_rare_atom += 1

            # Side figure: strict all-variants check
            all_csets = [c0] + [vr[0] for vr in dit["variant_refs"]]
            if all(cs not in train_full_sets_all for cs in all_csets):
                if any(cs and all(a in recurring_atoms_all for a in cs) for cs in all_csets):
                    side_gate1_all_variants += 1

        gate1_count = len(gate1_indices)
        gate1_set = set(gate1_indices)
        gate1_passed = gate1_count >= g_target

        gate1_summary = {
            "N_dev_executable": n_dev,
            "N_dev_nonempty_refs": n_dev_nonempty,
            "dev_empty_reference_count": dev_empty_ref,
            "dev_first_query_interrupted_at_limit": dev_interrupted,
            "dev_first_query_sql_error": dev_sql_error,
            "dev_unexecutable_dropped": dev_unexecutable,
            "g_5pct_ceil": g_target,
            "train_questions": len(train_items),
            "train_groups": len(train_group_ids),
            "distinct_atoms_in_train": len(train_group_freq),
            "recurring_atoms_ge2_train_groups": len(recurring_atoms),
            "side_dev_unseen_template_group": template_novel_count,
            "dev_unseen_full_convention_set": unseen_full_set_first,
            "dev_unseen_with_rare_or_new_atom": unseen_with_rare_atom,
            "gate1_new_combinations_count": gate1_count,
            "side_gate1_all_variants_unseen_count": side_gate1_all_variants,
            "gate1_passed": gate1_passed,
        }

        # Gate 2: ALWAYS run both cheap rivals (strictly receiving dev_texts only; no union; single rival chosen on train)
        chosen_rival, train_selection_diag = select_strongest_rival_on_train(train_items, con)
        dev_preds = fit_and_predict_rivals(train_items, dev_texts, con)
        nn_scores = score_predictions(dev_preds["nn_template"], dev_eval_items, gate1_set, con)
        clf_scores = score_predictions(dev_preds["conv_classifier"], dev_eval_items, gate1_set, con)

        chosen_scores = nn_scores if chosen_rival == "nn_template" else clf_scores
        ceiling_n_minus_g = n_dev - g_target
        gate2_passed_without_empty = (
            chosen_scores["correct_without_empty_refs"] <= ceiling_n_minus_g
            and chosen_scores["remaining_gate1_without_empty_refs"] >= g_target
        )
        gate2_passed_with_empty = (
            chosen_scores["correct_with_empty_refs"] <= ceiling_n_minus_g
            and chosen_scores["remaining_gate1_with_empty_refs"] >= g_target
        )

        gate2_summary = {
            "ceiling_N_minus_g": ceiling_n_minus_g,
            "chosen_single_rival_on_train": chosen_rival,
            "train_rival_selection": train_selection_diag,
            "nn_template": nn_scores,
            "conv_classifier": clf_scores,
            "gate2_passed_without_empty_refs": gate2_passed_without_empty,
            "gate2_passed_with_empty_refs": gate2_passed_with_empty,
            "gate2_passed": gate2_passed_without_empty,
        }

        # Gate 3: ALWAYS run train-only greedy cover vs 8,192-token window
        cover = greedy_train_cover(train_items, recurring_atoms)
        cover_text = "\n\n".join(f"Q: {it['realized_text']}\nSQL: {it['primary_sql']}" for it in cover)
        q_tok_bytes = [est_tokens_bytes(it["realized_text"]) for it in train_items]
        p95_q_bytes = int(np.percentile(q_tok_bytes, 95)) if q_tok_bytes else 0
        schema_tok_b = est_tokens_bytes(schema_ddl)
        cover_tok_b = est_tokens_bytes(cover_text)
        total_tok_b = schema_tok_b + cover_tok_b + p95_q_bytes

        q_tok_wp = [est_tokens_wordpunct(it["realized_text"]) for it in train_items]
        p95_q_wp = int(np.percentile(q_tok_wp, 95)) if q_tok_wp else 0
        schema_tok_wp = est_tokens_wordpunct(schema_ddl)
        cover_tok_wp = est_tokens_wordpunct(cover_text)
        total_tok_wp = schema_tok_wp + cover_tok_wp + p95_q_wp

        fits_window_bytes = total_tok_b <= WINDOW_TOKENS
        fits_window_wp = total_tok_wp <= WINDOW_TOKENS
        gate3_summary = {
            "recurring_atoms_covered": len(recurring_atoms),
            "greedy_cover_examples": len(cover),
            "schema_tokens_bytes4": schema_tok_b,
            "cover_tokens_bytes4": cover_tok_b,
            "p95_question_tokens_bytes4": p95_q_bytes,
            "total_tokens_bytes4": total_tok_b,
            "fits_8192_bytes4": fits_window_bytes,
            "total_tokens_wordpunct": total_tok_wp,
            "fits_8192_wordpunct": fits_window_wp,
            "g4_window_verdict": "STOP_G4_FITS_IN_WINDOW" if fits_window_bytes else "EXCEEDS_8192_WINDOW",
        }

        if not gate1_passed:
            verdict = "STOP_GATE1_NOVELTY"
        elif not gate2_passed_without_empty:
            verdict = "STOP_GATE2_RIVAL"
        elif fits_window_bytes:
            verdict = "STOP_G4_FITS_IN_WINDOW"
        else:
            verdict = "OPEN_FOR_SCREEN_PLAN"

        return {
            "verdict": verdict,
            "input_sha256": {"train_json": train_sha, "dev_json": dev_sha, "sqlite": sqlite_sha},
            "gate1": gate1_summary,
            "gate2": gate2_summary,
            "gate3": gate3_summary,
            "elapsed_seconds": round(time.perf_counter() - t0, 3),
        }
    finally:
        con.close()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("train_json", type=Path, help="Path to atis.train.json")
    parser.add_argument("dev_json", type=Path, help="Path to dev JSON (question-split == dev)")
    parser.add_argument("atis_sqlite", type=Path, help="Path to atis.sqlite (opened read-only)")
    parser.add_argument("--dev-sha256", type=str, default=None, help="Optional expected SHA-256 of dev JSON")
    parser.add_argument("--out", type=Path, default=None, help="Optional aggregates-only JSON output path")
    parser.add_argument("--allow-synthetic", action="store_true", help="Skip ATIS SHA-256 pin check (synthetic tests only)")
    args = parser.parse_args(argv)

    report = run_atis_supply_count(
        args.train_json,
        args.dev_json,
        args.atis_sqlite,
        verify_sha256=not args.allow_synthetic,
        expected_dev_sha256=args.dev_sha256,
    )
    payload = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.out is not None:
        args.out.write_text(payload, encoding="utf-8")
    print(payload, end="")


if __name__ == "__main__":
    main()
