"""
Independent, AST-safe (zero eval) deterministic grader for ST13-B Quad-Skill Benchmark.
Runs ONLY on Mars against Mars-local st13b-dev-keys.json (or st13b-blind-SEALED.json once frozen).
"""
from __future__ import annotations
import ast, json, operator, re, sys
from pathlib import Path

BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
}
CMP_OPS = {
    ast.Gt: operator.gt,
    ast.Lt: operator.lt,
    ast.GtE: operator.ge,
    ast.LtE: operator.le,
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
}

def safe_eval_arith(expr: str, env: dict[str, int]) -> int:
    tree = ast.parse(expr.strip(), mode="eval")
    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int) and not isinstance(node.value, bool):
            return int(node.value)
        if isinstance(node, ast.Name) and node.id in env:
            return env[node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            v = ev(node.operand)
            return -v if isinstance(node.op, ast.USub) else v
        if isinstance(node, ast.BinOp) and type(node.op) in BIN_OPS:
            return BIN_OPS[type(node.op)](ev(node.left), ev(node.right))
        raise ValueError("disallowed arith node")
    return ev(tree)

def safe_eval_cond(expr: str, env: dict[str, int]) -> bool:
    tree = ast.parse(expr.strip(), mode="eval")
    node = tree.body
    if not isinstance(node, ast.Compare) or len(node.ops) != 1 or len(node.comparators) != 1:
        raise ValueError("disallowed cond")
    op = type(node.ops[0])
    if op not in CMP_OPS:
        raise ValueError("disallowed cmp op")
    return CMP_OPS[op](safe_eval_arith(ast.unparse(node.left), env),
                       safe_eval_arith(ast.unparse(node.comparators[0]), env))

DSL_RE = re.compile(r"^\s*fn\(\s*([a-z])\s*,\s*([a-z])\s*\)\s*=>\s*\{\s*([^?{}]+)\?\s*([^:{}]+):\s*([^{}]+)\}\s*$")

def parse_dsl(text: str):
    m = DSL_RE.match(text.strip())
    if not m:
        return None
    return m.group(1), m.group(2), m.group(3).strip(), m.group(4).strip(), m.group(5).strip()

def grade_dsl(pred: str, meta: dict) -> bool:
    parsed = parse_dsl(pred)
    if parsed is None:
        return False
    v1, v2, cond, t_e, f_e = parsed
    if (v1, v2) != (meta["v1"], meta["v2"]):
        return False
    try:
        for a in range(-8, 9):
            for b in range(-8, 9):
                env = {v1: a, v2: b}
                pv = safe_eval_arith(t_e, env) if safe_eval_cond(cond, env) else safe_eval_arith(f_e, env)
                gv = safe_eval_arith(meta["t_expr"], env) if safe_eval_cond(meta["cond"], env) else safe_eval_arith(meta["f_expr"], env)
                if pv != gv:
                    return False
        return True
    except Exception:
        return False

def canonical_pipe(s: str) -> list[str]:
    return [part.strip() for part in s.strip().split("|")]

def grade_massive(pred: str, gold: str) -> bool:
    p_parts = canonical_pipe(pred)
    g_parts = canonical_pipe(gold)
    if len(p_parts) != len(g_parts) or p_parts[0] != g_parts[0]:
        return False
    for pp, gp in zip(p_parts[1:], g_parts[1:], strict=True):
        if "=" not in pp or "=" not in gp:
            return False
        pk, pv = pp.split("=", 1)
        gk, gv = gp.split("=", 1)
        if pk.strip() != gk.strip() or pv.strip() != gv.strip():
            return False
    return True

def grade_ud_pos(pred: str, gold: str) -> bool:
    return " ".join(pred.strip().split()) == " ".join(gold.strip().split())

def grade_bind_swap(pred: str, gold: str) -> bool:
    return grade_massive(pred, gold)

def grade_one(skill: str, pred: str, key: dict) -> bool:
    s = pred.strip()
    if "\n" in s:
        return False
    if skill == "ud_pos":
        return grade_ud_pos(s, key["answer"])
    if skill == "massive_disjoint":
        return grade_massive(s, key["answer"])
    if skill == "dsl_calc":
        return grade_dsl(s, key["meta"])
    if skill == "bind_swap":
        return grade_bind_swap(s, key["answer"])
    raise ValueError(skill)

def score_predictions(preds: dict[str, str], keys: dict[str, dict]) -> dict:
    assert set(preds.keys()) == set(keys.keys()), f"key mismatch: {len(preds)} vs {len(keys)}"
    by_skill = {sk: dict(correct=0, total=0) for sk in ("ud_pos", "massive_disjoint", "dsl_calc", "bind_swap")}
    pair_hits = {}
    total_ok = 0
    for cid, key in keys.items():
        sk = key["skill"]
        ok = grade_one(sk, preds[cid], key)
        by_skill[sk]["total"] += 1
        if ok:
            by_skill[sk]["correct"] += 1
            total_ok += 1
        if sk == "bind_swap":
            pid = key["meta"]["pair_id"]
            pair_hits.setdefault(pid, []).append(ok)
    both_pairs = sum(1 for v in pair_hits.values() if len(v) == 2 and all(v))
    return dict(
        exact=total_ok,
        total=len(keys),
        pct=round(100.0 * total_ok / len(keys), 2),
        by_skill=by_skill,
        bind_swap_complete_pairs=f"{both_pairs}/{len(pair_hits)}",
    )

if __name__ == "__main__":
    base = Path("/Users/xyz/deco-scratch/st13-b")
    keys = json.loads((base / "st13b-dev-keys.json").read_text())
    if len(sys.argv) == 1:
        gold_preds = {k: v["answer"] for k, v in keys.items()}
        res_gold = score_predictions(gold_preds, keys)
        assert res_gold["exact"] == len(keys), f"gold failed: {res_gold}"
        bad_preds = {k: "WRONG" for k in keys}
        res_bad = score_predictions(bad_preds, keys)
        assert res_bad["exact"] == 0
        ex_dsl = next(v for v in keys.values() if v["skill"] == "dsl_calc")
        v1, v2 = ex_dsl["meta"]["v1"], ex_dsl["meta"]["v2"]
        alt = f"fn({v1},{v2})=>{{{ex_dsl['meta']['cond']}?({ex_dsl['meta']['t_expr']})+0:({ex_dsl['meta']['f_expr']})-0}}"
        assert grade_one("dsl_calc", alt, ex_dsl), "equivalent DSL failed"
        print(f"[PASS] Independent ST13-B grader self-test: gold={res_gold['exact']}/{res_gold['total']} (pairs {res_gold['bind_swap_complete_pairs']}), bad=0/{res_bad['total']}, equiv_dsl=True")
    else:
        key_path = Path(sys.argv[1])
        pred_path = Path(sys.argv[2])
        k = json.loads(key_path.read_text())
        if "keys" in k:
            k = k["keys"]
        p = json.loads(pred_path.read_text())
        print(json.dumps(score_predictions(p, k), indent=2))
