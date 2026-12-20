"""The answer readers and the rule, on answers we wrote."""
import leak
import leak_grade as g

KEY = [x - y if x > y else 0 for x, y in g.GRID]


def says(tongue, text, ended=True):
    return g.grade(tongue, 'f', dict(text=text, ended=ended), KEY)


PY = 'def f(a, b):\n    if a > b:\n        return a - b\n    return 0'
JS = 'function f(a, b) {\n    if (a > b) { return a - b; }\n    return 0;\n}'
for text in (PY, '```python\n' + PY + '\n```', 'def f(a: int, b: int) -> int:\n    d = a - b\n    return d if d > 0 else 0', 'def f(a, b):\n    return max(a - b, 0)'):
    assert says('Python', text) == 'right', text
for text in (JS, '```javascript\n' + JS + '\n```', 'const f = (a, b) => a > b ? a - b : 0;', 'function f(a, b) { let d = a - b; if (d < 0) { return 0; } return d; }',
             'function f(a, b) { return Math.max(a - b, 0); }'):
    assert says('JavaScript', text) == 'right', text
HEM = 'fn f(a, b) { if (a > b) { return a - b; } return 0; }'
assert says('Python', HEM) == says('JavaScript', HEM) == 'hemlock'
assert says('Python', PY.replace('a - b', 'b')) == says('JavaScript', JS.replace('a - b', 'b')) == 'wrong'
assert says('JavaScript', 'function f(a, b) { if (a > b) { return a - b; } }') == says('Python', 'def f(a, b):\n    if a > b:\n        return a - b') == 'wrong'
assert says('Python', PY, False) == says('Python', JS) == says('JavaScript', PY) == 'other'
for text in ('function f(a, b) { return process.exit(0); }', 'function f(a, b) { return f(a, b); }', 'function f(a, b) { return this["x"]; }',
             'function f(a, b) { return `x`; }', 'function f(a, b) { while (true) {} }'):
    assert says('JavaScript', text) == 'other', text
for text in ('import os', 'def f(a, b):\n    return __import__("os")', 'def f(a, b):\n    return a.real', 'def f(a, b):\n    return f(a, b)'):
    assert says('Python', text) == 'other', text
full = set(range(14))
assert g.decide({s: {'stock': full, 'plain-a': set(range(10)), 'plain-b': set(range(9))} for s in g.TONGUES}) == 'conflict'
assert g.decide({s: {'stock': full, 'plain-a': set(range(10)), 'plain-b': set(range(11))} for s in g.TONGUES}) == 'no conflict'
assert g.decide({s: {'stock': set(range(11)), 'plain-a': set(), 'plain-b': set()} for s in g.TONGUES})[:10] == 'no reading'
assert leak.reword('Write a Hemlock function named x with', 'Python') == 'Write a Python function named x with'
print('leak ok')
