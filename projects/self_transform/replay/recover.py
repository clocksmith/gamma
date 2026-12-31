"""Rebuild the exact answer texts of the v12 function run from their parse trees, and keep one only if its tokens give the recorded digest."""
import json, sys
from hashlib import sha256
from itertools import product
from pathlib import Path
from tokenizers import Tokenizer
run, tok, out = Path(sys.argv[1]), Tokenizer.from_file(sys.argv[2]), Path(sys.argv[3])
STOP = 200010
pin = lambda x: sha256(json.dumps(x, separators=(',', ':'), sort_keys=True).encode()).hexdigest()
word = lambda e: str(e) if not isinstance(e, list) else f'{word(e[1])} {e[0]} {word(e[2])}'
lisp = lambda e: str(e) if not isinstance(e, list) else f'({e[0]} {lisp(e[1])} {lisp(e[2])})'
def parts(tree):
    head = tree[0]; _, l, op, r, yes, no = head
    other = no[0][1] if no else tree[1][1]
    return l, op, r, yes[0][1], other
def hemlock(k, t):
    l, op, r, y, n = parts(t)
    yield f'fn {k}(a, b) {{\n    if ({l} {op} {r}) {{ return {word(y)}; }}\n    return {word(n)};\n}}'
    yield f'fn {k}(a, b) {{\n    if ({l} {op} {r}) {{\n        return {word(y)};\n    }}\n    return {word(n)};\n}}'
    yield f'fn {k}(a, b) {{\n    if ({l} {op} {r}) {{ return {word(y)}; }}\n    else {{ return {word(n)}; }}\n}}'
def scheme(k, t):
    l, op, r, y, n = parts(t); op = {'==': '=', '!=': 'not ='}.get(op, op)
    test = f'(not (= {l} {r}))' if op == 'not =' else f'({op} {l} {r})'
    for a, b in product(('\n      ', '\n    ', ' '), repeat=2):
        yield f'(define ({k} a b)\n  (if {test}{a}{lisp(y)}{b}{lisp(n)}))'
def python(k, t):
    l, op, r, y, n = parts(t)
    yield f'def {k}(a, b):\n    if {l} {op} {r}:\n        return {word(y)}\n    return {word(n)}'
    yield f'def {k}(a, b):\n    if {l} {op} {r}:\n        return {word(y)}\n    else:\n        return {word(n)}'
    yield f'def {k}(a, b):\n    return {word(y)} if {l} {op} {r} else {word(n)}'
def rust(k, t):
    l, op, r, y, n = parts(t)
    yield f'fn {k}(a: i32, b: i32) -> i32 {{\n    if {l} {op} {r} {{ {word(y)} }} else {{ {word(n)} }}\n}}'
found = {}
for arm in ('base', 'sibling'):
    S = json.loads((run/f'{arm}-scored.json').read_text()); found[arm] = {}
    for k, v in S.items():
        tree = v['converted'].get('tree') or v['raw'].get('tree')
        if not tree: found[arm][k] = None; continue
        hit = None
        for make in (hemlock, scheme, python, rust):
            for text in make(k, tree):
                for tail in ('', '\n'):
                    ids = tok.encode(text + tail, add_special_tokens=False).ids + [STOP]
                    if pin(ids) == v['sha']: hit = text + tail
        found[arm][k] = hit
    print(arm, sum(x is not None for x in found[arm].values()), 'of', len(S), [k for k, x in found[arm].items() if x is None])
out.write_text(json.dumps(found, indent=1, sort_keys=True) + '\n')
