"""
Independent Mars-Only Grader for ST13-C (Quad-Skill Joint Specialization).
Never uploaded to Jupiter; grades predictions JSON against Mars-only dev or blind keys.
Skills:
  1. ud_pos           : exact whitespace-normalized Universal POS sequence match
  2. massive_disjoint : exact intent|slot=val sequence match
  3. rpn_vm           : sandboxed custom stack-VM execution over all 289 pairs in [-8..8]^2
  4. bind_swap        : exact entity=<name>|bits=<VDF>|verdict=<V> match + matched-pair completeness
"""
from __future__ import annotations
import ast, json, re, sys
from pathlib import Path

INT_LIT_RE = re.compile(r"^#-?\d+$")

ALLOWED_BINOPS = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b}
ALLOWED_UNOPS = {ast.UAdd: lambda a: +a, ast.USub: lambda a: -a}
ALLOWED_CMP = {
    ast.Gt: lambda a, b: a > b, ast.Lt: lambda a, b: a < b,
    ast.GtE: lambda a, b: a >= b, ast.LtE: lambda a, b: a <= b,
    ast.Eq: lambda a, b: a == b,
}

def safe_eval_py(expr_str: str, env: dict[str, int]) -> int | bool:
    tree = ast.parse(expr_str, mode="eval").body
    def _ev(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, int):
            return node.value
        if isinstance(node, ast.Name) and node.id in env:
            return env[node.id]
        if isinstance(node, ast.UnaryOp) and type(node.op) in ALLOWED_UNOPS:
            return ALLOWED_UNOPS[type(node.op)](_ev(node.operand))
        if isinstance(node, ast.BinOp) and type(node.op) in ALLOWED_BINOPS:
            return ALLOWED_BINOPS[type(node.op)](_ev(node.left), _ev(node.right))
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in ALLOWED_CMP:
            return ALLOWED_CMP[type(node.ops[0])](_ev(node.left), _ev(node.comparators[0]))
        raise ValueError(f"disallowed AST node: {ast.dump(node)}")
    return _ev(tree)

def eval_rpn_vm(code: str, a: int, b: int) -> int | None:
    toks = code.strip().split()
    if not toks or len(toks) > 32:
        return None
    st: list[int] = []
    for tok in toks:
        if tok == "@1":
            st.append(a)
        elif tok == "@2":
            st.append(b)
        elif INT_LIT_RE.match(tok):
            st.append(int(tok[1:]))
        elif tok in ("AD", "SB", "ML", "GT", "GE", "LT", "LE", "EQ"):
            if len(st) < 2:
                return None
            y = st.pop()
            x = st.pop()
            if tok == "AD": st.append(x + y)
            elif tok == "SB": st.append(x - y)
            elif tok == "ML": st.append(x * y)
            elif tok == "GT": st.append(1 if x > y else 0)
            elif tok == "GE": st.append(1 if x >= y else 0)
            elif tok == "LT": st.append(1 if x < y else 0)
            elif tok == "LE": st.append(1 if x <= y else 0)
            elif tok == "EQ": st.append(1 if x == y else 0)
        elif tok == "IF":
            if len(st) < 3:
                return None
            f_v = st.pop()
            t_v = st.pop()
            c_v = st.pop()
            st.append(t_v if c_v != 0 else f_v)
        else:
            return None
    return st[0] if len(st) == 1 else None

def grade_rpn_vm(pred: str, meta: dict) -> bool:
    line = pred.strip().splitlines()[0].strip() if pred.strip() else ""
    if not line:
        return False
    v1, v2 = meta["v1"], meta["v2"]
    for a in range(-8, 9):
        for b in range(-8, 9):
            got = eval_rpn_vm(line, a, b)
            if got is None:
                return False
            env = {v1: a, v2: b}
            exp = safe_eval_py(meta["t_py"], env) if safe_eval_py(meta["cond_py"], env) else safe_eval_py(meta["f_py"], env)
            if got != exp:
                return False
    return True

def grade_one(skill: str, pred: str, key: dict) -> bool:
    p = pred.strip()
    if "\n" in p:
        return False
    if skill == "ud_pos":
        return p.split() == key["answer"].split()
    if skill == "massive_disjoint":
        return p == key["answer"]
    if skill == "rpn_vm":
        return grade_rpn_vm(p, key["meta"])
    if skill == "bind_swap":
        return p == key["answer"]
    raise ValueError(skill)

def score_predictions(preds: dict[str, str], keys: dict[str, dict]) -> dict:
    assert set(preds.keys()) == set(keys.keys()), f"case mismatch: {len(preds)} vs {len(keys)}"
    by_skill = {sk: dict(correct=0, total=0) for sk in ["ud_pos", "massive_disjoint", "rpn_vm", "bind_swap"]}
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
    base = Path("/Users/xyz/deco-scratch/st13-c")
    if len(sys.argv) == 1:
        keys = json.loads((base / "st13c-dev-keys.json").read_text())
        gold_preds = {k: v["answer"] for k, v in keys.items()}
        res_gold = score_predictions(gold_preds, keys)
        assert res_gold["exact"] == len(keys), f"gold failed: {res_gold}"
        bad_preds = {k: "WRONG" for k in keys}
        res_bad = score_predictions(bad_preds, keys)
        assert res_bad["exact"] == 0
        # Verify functionally equivalent alternative RPN program (adding #0 AD on end) passes!
        ex_vm = next(v for v in keys.values() if v["skill"] == "rpn_vm")
        alt = ex_vm["answer"] + " #0 AD"
        assert grade_one("rpn_vm", alt, ex_vm), "equivalent RPN failed"
        # Verify JS-style answer fails cleanly!
        assert not grade_one("rpn_vm", "fn(x,y)=>{x>2?x:y}", ex_vm), "JS answer should fail"
        print(f"[PASS] Independent ST13-C grader self-test: gold={res_gold['exact']}/{res_gold['total']} (pairs {res_gold['bind_swap_complete_pairs']}), bad=0/{res_bad['total']}, equiv_rpn=True, js_rejected=True")
    else:
        key_path = Path(sys.argv[1])
        pred_path = Path(sys.argv[2])
        k = json.loads(key_path.read_text())
        if "keys" in k:
            k = k["keys"]
        p = json.loads(pred_path.read_text())
        print(json.dumps(score_predictions(p, k), indent=2))
