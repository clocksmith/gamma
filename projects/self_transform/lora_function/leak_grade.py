"""Score the Python and JavaScript answers on the 324-input grid. No answer runs as Python, and JavaScript runs only after a token check.

python3 leak_grade.py RUN_FOLDER DATA_FOLDER   (needs OUTPUTS-9.sha256, written and pushed first)
"""
import ast
from hashlib import sha256
from itertools import product
import json
import operator as op
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
GRID = tuple(product(range(-5, 13), repeat=2))
TONGUES = ('Python', 'JavaScript')
FORMS = ('plain', 'linear', 'fold', 'scrambled', 'local')
ARMS = ('stock', *(f'{a}-{o}' for o in 'ab' for a in FORMS), 'public')
BIN = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.FloorDiv: op.floordiv, ast.Mod: op.mod}
CMP = {ast.Lt: op.lt, ast.LtE: op.le, ast.Gt: op.gt, ast.GtE: op.ge, ast.Eq: op.eq, ast.NotEq: op.ne}
CALLS = {'min': min, 'max': max, 'abs': abs}
WORDS = {'function', 'let', 'const', 'var', 'if', 'else', 'return', 'true', 'false'}
TOKEN = re.compile(r'\s+|Math\.(?:min|max|abs)\b|[A-Za-z_]\w*|\d+|=>|[=!]==?|[<>]=?|&&|\|\||\*\*|[-+*%]=?|[=!(){},;?:]')


class Bad(Exception):
    pass


def bare(text):
    m = re.fullmatch(r'```\w*\n(.*?)\n?```', text.strip(), re.S)
    return (m[1] if m else text).strip()


def value(e, env):
    if isinstance(e, ast.Name) and e.id in env:
        return env[e.id]
    if isinstance(e, ast.Constant) and type(e.value) in (int, bool):
        return e.value
    if isinstance(e, ast.UnaryOp):
        x = value(e.operand, env)
        if isinstance(e.op, ast.Not):
            return not x
        if isinstance(e.op, (ast.USub, ast.UAdd)):
            return -x if isinstance(e.op, ast.USub) else +x
    if isinstance(e, ast.BinOp):
        x, y = value(e.left, env), value(e.right, env)
        if isinstance(e.op, ast.Pow) and 0 <= y <= 4:
            return x**y
        if type(e.op) in BIN:
            return BIN[type(e.op)](x, y)
    if isinstance(e, ast.Compare):
        x = value(e.left, env)
        for o, right in zip(e.ops, e.comparators, strict=True):
            y = value(right, env)
            if type(o) not in CMP:
                raise Bad
            if not CMP[type(o)](x, y):
                return False
            x = y
        return True
    if isinstance(e, ast.BoolOp):
        for x in e.values:
            x = value(x, env)
            if bool(x) == isinstance(e.op, ast.Or):
                break
        return x
    if isinstance(e, ast.IfExp):
        return value(e.body if value(e.test, env) else e.orelse, env)
    if isinstance(e, ast.Call) and isinstance(e.func, ast.Name) and e.func.id in CALLS and not e.keywords and len(e.args) >= 1:
        xs = [value(x, env) for x in e.args]
        return CALLS[e.func.id](*xs)
    raise Bad


def block(body, env):
    for s in body:
        if isinstance(s, ast.Return) and s.value:
            return value(s.value, env)
        if isinstance(s, ast.If):
            x = block(s.body if value(s.test, env) else s.orelse, env)
            if x is not None:
                return x
        elif isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name):
            env[s.targets[0].id] = value(s.value, env)
        elif not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)):
            raise Bad
    return None


def python(name, text):
    f = ast.parse(text).body
    if len(f) != 1 or not isinstance(f[0], ast.FunctionDef) or f[0].name != name or [x.arg for x in f[0].args.args] != ['a', 'b']:
        raise Bad
    return [block(f[0].body, dict(a=a, b=b)) for a, b in GRID]


def javascript(name, text):
    tokens, at = [], 0
    while at < len(text):
        m = TOKEN.match(text, at)
        if not m:
            raise Bad
        at = m.end()
        tokens += [] if m[0].isspace() else [m[0]]
    words = [x for x in tokens if re.match(r'[A-Za-z_]', x) and not x.startswith('Math.')]
    made = {y for x, y in zip(tokens, tokens[1:]) if x in ('let', 'const', 'var')}
    if words.count(name) != 1 or set(words) - WORDS - made - {name, 'a', 'b'}:
        raise Bad
    code = ('const vm=require("vm"),[s,n,g]=JSON.parse(require("fs").readFileSync(0));'
            'console.log(vm.runInNewContext(s+";\\nJSON.stringify("+JSON.stringify(g)+".map(([a,b])=>"+n+"(a,b)))",{},{timeout:2000}))')
    r = subprocess.run(['node', '-e', code], input=json.dumps([text, name, GRID]), capture_output=True, text=True, timeout=20)
    if r.returncode:
        raise Bad
    return json.loads(r.stdout)


def grade(tongue, name, pred, key):
    """right, wrong (runs, wrong values), hemlock (wrote Hemlock's fn), other."""
    text = bare(pred['text'])
    if not pred['ended']:
        return 'other'
    try:
        got = (python if tongue == 'Python' else javascript)(name, text)
        return 'right' if all(type(x) is int and x == y for x, y in zip(got, key, strict=True)) else 'wrong'
    except (Bad, SyntaxError, ValueError, TypeError, ArithmeticError, RecursionError):
        return 'hemlock' if re.match(r'fn\s', text) else 'other'


def decide(right):
    """right maps tongue to arm to the set of requests answered correctly."""
    usable = [s for s in TONGUES if len(right[s]['stock']) >= 12]
    if not usable:
        return 'no reading, stock is too weak'
    lost = {s: [len(right[s]['stock'] - right[s][f'plain-{o}']) for o in 'ab'] for s in usable}
    return 'conflict' if any(min(x) >= 4 for x in lost.values()) else 'no conflict'


def main(folder, data):
    locked = {n: d for d, n in (x.split() for x in (HERE / 'OUTPUTS-9.sha256').read_text().splitlines())}
    names = [f'{a}-{s}' for a in ARMS for s in TONGUES]
    if locked.keys() != {'status', 'events.jsonl'} | {n + '.predictions' for n in names}:
        raise SystemExit('lock')
    for n, d in locked.items():
        if sha256((folder / n).read_bytes()).hexdigest() != d:
            raise SystemExit('not the locked file: ' + n)
    events = [json.loads(x) for x in (folder / 'events.jsonl').read_text().splitlines()]
    if (folder / 'status').read_text().strip() != '0' or events[-1]['event'] != 'complete':
        raise SystemExit('the run did not finish')
    if [e['arm'] for e in events if e['event'] == 'restored'] != list(ARMS) or [e['arm'] for e in events if e['event'] == 'decode'] != names:
        raise SystemExit('arms')
    keys = json.loads((data / 'dev-keys.json').read_text())
    items = {s: {a: {k: grade(s, k, p, keys[k]) for k, p in json.loads((folder / f'{a}-{s}.predictions').read_text()).items()}
                 for a in ARMS} for s in TONGUES}
    if any(v.keys() != keys.keys() for x in items.values() for v in x.values()):
        raise SystemExit('requests')
    right = {s: {a: {k for k, v in x.items() if v == 'right'} for a, x in arms.items()} for s, arms in items.items()}
    table = {s: {a: dict({k: sum(v == k for v in x.values()) for k in ('right', 'wrong', 'hemlock', 'other')},
                         lost=sorted(right[s]['stock'] - right[s][a]), gained=sorted(right[s][a] - right[s]['stock']))
                 for a, x in arms.items()} for s, arms in items.items()}
    print(json.dumps(dict(verdict=decide(right), table=table, items=items), indent=1, sort_keys=True))


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
