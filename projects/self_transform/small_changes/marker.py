"""Is a commit's change one whole function, does its test tell the old one from the new one, and does a reply's function pass that test?

usage: marker.py one-function REPOSITORY COMMIT FILE
       marker.py separates REPOSITORY COMMIT FILE [--packages FOLDER] [--python PYTHON]
       marker.py mark REPOSITORY COMMIT FILE REPLY.txt [--packages FOLDER] [--python PYTHON] [--report REPORT.json]
       marker.py kit FOLDER
Prints one line of JSON: `said`, and a `why` from REASONS. `one-function` also gives the function's name, its lines before and after, and its bytes.
It never prints a file's text, a path, a test's name or what a test wrote. JavaScript (.js .mjs .cjs) and Python only.

The repository is only read. Tests run in a throwaway copy of the commit's tree, made by git archive, in macOS's sandbox: no network, no graphics
processor, no app, no write outside the copy, none of the caller's environment, and at most 60 seconds each. Every run gets a fresh copy and a
fresh home. Nothing is installed. The copies share their blocks on the disk with the first one, so they take little room.

A mark rests on the names of the tests that ran, so only node:test, vitest and Python's unittest count. With the true function the same tests have to
pass twice, and nothing may be skipped. With the old one the same tests have to run, and one of them has to fail, by name and twice.
`separates` also tries functions that return nothing, that end the process and, if the true one is async, that never come back. Each test file that
tells old from new has to catch all of them by itself. That is stricter than asking it of all test files together.

`mark` says pass if exactly these tests pass, and fail if all of them ran and one failed. A fail is silent if nothing but the test shows it. It is not
if the reply holds no such function or other code besides, if the file doesn't parse with it, or if it gives the old function back. `mark` says
unknown if the run settles nothing: it took too long, or a test was skipped, cancelled or missing. It says can't run if the true function fails here.
--report writes each test's name and what became of it with the reply. --packages links FOLDER's node_modules into the copy, to read, and vitest comes
from there. `kit` prints a digest of its packages' names and versions, as the other uses do. --python names another Python.
"""
import argparse
import ast
from collections import Counter, namedtuple
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import traceback

SECONDS = 60
SCRIPT, PYTHON = ('.js', '.mjs', '.cjs'), ('.py',)
TEST = re.compile(r'(?:^|[/_.-])(?:tests?|spec)(?:[/_.-]|$)', re.I)
CODE = re.compile(r'\.(?:[cm]?[jt]sx?|py|sh|c|cc|cpp|rs|go|rb|swift|html)$')  # a changed test file of these kinds has to run. Others are data
REASONS = {
    'language': 'only JavaScript and Python run here',
    'new file': 'the file is not on both sides of the commit',
    'not here': 'this clone does not hold every file of the commit, and none is fetched',
    'same': 'the commit does not change the file',
    'unreadable': 'a version of the file does not parse here',
    'comment': 'only the comment right above the function changes besides it',
    'outside': 'the change is not inside one named function',
    'twice': 'the function around the change shares its name with another',
    'no test': 'no changed test file is left in the tree',
    'test language': 'a changed test file is of a kind that does not run here',
    'uncertified': 'a changed test file uses a plain script or another runner, or checks something outside its named tests',
    'uncertain': 'a test file may hold tests that did not run: one is skipped or missing, or has a title twice, or sits in a function, or the runner has another name',
    'indirect': 'a test file registers tests in a loop or under a condition',
    'package': 'the test does not pass with the new function, and a package is missing',
    'new fails': 'the test does not pass with the new function',
    'old passes': 'the test passes with the old function too',
    'old unclear': 'with the old function not every test runs, or none fails twice by name, but the test does not pass either',
    'weak': 'the test also passes with a function that returns nothing, ends the process or never comes back',
    'round trip': 'the true or the old function does not come back whole from a code block',
    'unsteady': 'the same function passes once and fails once',
    'slow': 'a test takes over 60 seconds',
    'no function': 'the reply holds no such function in a form that fits',
    'several': 'the reply holds the function more than once',
    'form': 'the reply holds other code besides the one function',
    'broken': 'the file does not parse with the reply in it',
    'unchanged': 'the reply gives the old function back',
    'fails': 'the test fails with the reply',
    'reply slow': 'the test takes over 60 seconds with the reply',
    'unsettled': 'with the reply a test is skipped, cancelled, missing or out of time',
}
# acorn is part of Node. Units are what can be replaced as a whole, with byte offsets. An `export` before one is not part of it.
PARSE = r'''
const { parse } = require('internal/deps/acorn/acorn/dist/acorn'), text = require('fs').readFileSync(0, 'utf8'), units = [];
const options = { ecmaVersion: 'latest', allowHashBang: true, allowReturnOutsideFunction: true, allowAwaitOutsideFunction: true, checkPrivateFields: false };
let tree; try { tree = parse(text, { ...options, sourceType: 'module' }); } catch { try { tree = parse(text, { ...options, sourceType: 'script' }); } catch { console.log('null'); process.exit(); } }
const is = n => n && ['FunctionExpression', 'ArrowFunctionExpression'].includes(n.type), key = n => n.computed ? null : (n.key.type === 'PrivateIdentifier' ? '#' : '') + (n.key.name ?? n.key.value);
const at = n => Buffer.byteLength(text.slice(0, n)), add = (kind, name, n, f) => name && units.push({ kind, name: String(name), start: at(n.start), end: at(n.end), body: at(f.body.start), stop: at(f.body.end), block: f.body.type === 'BlockStatement', waits: f.async });
const walk = n => {
  if (Array.isArray(n)) return n.forEach(walk);
  if (!n || typeof n.type !== 'string') return;
  if (n.type === 'FunctionDeclaration') add('statement', n.id?.name, n, n);
  if (n.type === 'VariableDeclaration' && n.declarations.length === 1 && is(n.declarations[0].init)) add('statement', n.declarations[0].id.name, n, n.declarations[0].init);
  if (n.type === 'ExpressionStatement' && n.expression.type === 'AssignmentExpression' && is(n.expression.right) && n.expression.left.type === 'MemberExpression' && !n.expression.left.computed) add('statement', n.expression.left.property.name, n, n.expression.right);
  if (n.type === 'MethodDefinition' || n.type === 'PropertyDefinition' && is(n.value)) add('method', key(n), n, n.value);
  if (n.type === 'Property' && is(n.value)) add('property', key(n), n, n.value);
  for (const k in n) if (k !== 'type') walk(n[k]);
};
walk(tree); console.log(JSON.stringify(units));
'''


# Which runner does a JavaScript test file use, and can every test in it be found by reading? Each has to be a statement of its own, at the top or right
# in the callback of a group or of a test, with a title used once, by the runner's own name. Comments and other text play no part.
INSPECT = r'''
const { parse } = require('internal/deps/acorn/acorn/dist/acorn'), text = require('fs').readFileSync(0, 'utf8');
const options = { ecmaVersion: 'latest', allowHashBang: true, allowReturnOutsideFunction: true, allowAwaitOutsideFunction: true };
let tree; try { tree = parse(text, { ...options, sourceType: 'module' }); } catch { try { tree = parse(text, { ...options, sourceType: 'script' }); } catch { console.log('null'); process.exit(); } }
const from = new Set(), asserts = new Set(), tests = new Set(), groups = new Set(), bound = new Set(), found = new Set(), callbacks = new Set(), open = new Set(), titles = [];
let unsure = false, indirect = false, loose = false;
const isFunction = n => /Function/.test(n?.type), isAssert = x => /^(node:)?assert(\/strict)?$/.test(x), isRunner = x => x === 'node:test' || x === 'vitest';
const each = (n, f) => { for (const k in n) if (n[k] && typeof n[k] === 'object') for (const c of [n[k]].flat()) if (typeof c?.type === 'string') f(c, k); };
const required = n => n?.type === 'CallExpression' && n.callee.name === 'require' ? n.arguments[0]?.value : n?.type === 'MemberExpression' ? required(n.object) : null;
const names = n => n.type === 'Identifier' ? asserts.add(n.name) : n.type === 'ObjectPattern' && n.properties.forEach(p => names(p.value ?? p.argument));
const take = (name, local) => { const kind = /^(test|it)$/.test(name) ? tests : /^(describe|suite)$/.test(name) ? groups : null; if (kind && name === local) kind.add(name); else if (kind) unsure = true; };
const sources = n => {
  if (n.type === 'ImportDeclaration') {
    const x = n.source.value; from.add(x);
    for (const y of n.specifiers) {
      if (isAssert(x) || x === 'vitest' && ['expect', 'assert'].includes(y.imported?.name)) asserts.add(y.local.name);
      if (isRunner(x)) y.type === 'ImportNamespaceSpecifier' ? unsure = true : take(y.imported?.name ?? 'test', y.local.name);
    }
    return;
  }
  if (n.type === 'ImportExpression') { from.add(n.source.value); if (isRunner(n.source.value)) unsure = true; }
  if (n.type === 'VariableDeclarator' && isAssert(required(n.init))) names(n.id);
  if (n.type === 'VariableDeclarator' && isRunner(required(n.init)) && n.init.type === 'CallExpression') {
    bound.add(n.init).add(n.id);
    if (n.id.type === 'Identifier') take('test', n.id.name); else for (const p of n.id.properties) p.type === 'Property' && p.value.type === 'Identifier' ? take(p.key.name, p.value.name) : unsure = true;
  }
  if (n.type === 'CallExpression' && required(n)) { from.add(required(n)); if (isRunner(required(n)) && !bound.has(n)) unsure = true; }
  each(n, sources);
};
sources(tree);
// What a call registers: a test, a group or nothing.
const registers = n => {
  if (n.type !== 'CallExpression') return null;
  const props = [], table = n.callee.type === 'CallExpression'; let c = table ? n.callee.callee : n.callee;
  for (; c.type === 'MemberExpression'; c = c.object) props.unshift(c.computed ? null : c.property.name);
  if (c.type !== 'Identifier') return null;
  if (!tests.has(c.name) && !groups.has(c.name)) return props.at(-1) === 'test' && n.arguments.some(isFunction) ? 'test' : null;
  if (/^(before|after|beforeEach|afterEach|mock|skip|todo)$/.test(props[0])) return /^(skip|todo)$/.test(props[0]) ? 'test' : null;
  if (!props.every(x => /^(only|concurrent|sequential|each|for)$/.test(x))) { unsure = true; return null; }
  if (/^(each|for)$/.test(props.at(-1)) !== table) return null;  // the call that only takes the table
  return groups.has(c.name) ? 'group' : 'test';
};
const body = statements => { for (const s of statements) {
  let n = s.type === 'ExpressionStatement' ? s.expression : null; while (n && (n.type === 'AwaitExpression' || n.type === 'UnaryExpression' && n.operator === 'void')) n = n.argument;
  const kind = n && registers(n); if (!kind) continue;
  found.add(n);
  if (kind === 'test' && n.callee.type !== 'CallExpression') { const a = n.arguments[0]; titles.push(typeof a?.value === 'string' ? a.value : a?.type === 'TemplateLiteral' && !a.expressions.length ? a.quasis[0].value.cooked : null); }
  for (const f of n.arguments.filter(isFunction)) { callbacks.add(f); if (kind === 'group') open.add(f); if (f.body.type === 'BlockStatement') body(f.body.body); }
} };
body(tree.body);
const look = (n, inside, up) => {
  if (isFunction(n) && !callbacks.has(n)) inside = true;
  if (!found.has(n) && registers(n)) inside ? unsure = true : indirect = true;
  if (n.type === 'FunctionDeclaration' && /^[tT]est(?![a-z])/.test(n.id?.name) || n.type === 'VariableDeclarator' && /^[tT]est(?![a-z])/.test(n.id.name) && isFunction(n.init)) unsure = true;
  if (n.type === 'Identifier' && (tests.has(n.name) || groups.has(n.name))) {  // the runner's name may only be called, so that it gets no second name
    let k = up.length - 1; const [p, key] = up[k];
    const word = key === 'property' && !p.computed || key === 'key' && !p.computed && !p.shorthand;
    let at = p, by = key; while (at.type === 'MemberExpression' && by === 'object') [at, by] = up[--k];
    if (!word && !(at.type === 'CallExpression' && by === 'callee')) unsure = true;
  }
  if (n.type !== 'ImportDeclaration' && !(n.type === 'VariableDeclarator' && bound.has(n.id))) each(n, (c, k) => look(c, inside, [...up, [n, k]]));
};
look(tree, false, []);
const root = n => n.type === 'MemberExpression' ? root(n.object) : n.type === 'CallExpression' ? root(n.callee) : n;
const top = n => { if (isFunction(n) && !open.has(n)) return; if (n.type === 'ThrowStatement' || n.type === 'CallExpression' && asserts.has(root(n).name)) loose = true; each(n, top); };
top(tree);
const known = titles.filter(x => x !== null), other = [...from].some(x => /^(jest|@jest\/|mocha|ava|tap|uvu|jasmine|bun:test|@playwright\/test)/.test(x));
const runner = other || loose || from.has('node:test') === from.has('vitest') ? null : from.has('vitest') ? 'vitest' : 'node';
if (!tests.size || new Set(known).size < known.length) unsure = true;
console.log(JSON.stringify({ runner, unsure, indirect, names: known }));
'''
# The syntax tree without places, and so without spaces, comments and kinds of quotes. What stands inside a text counts.
SHAPE = r'''
const { parse } = require('internal/deps/acorn/acorn/dist/acorn'), text = require('fs').readFileSync(0, 'utf8');
const options = { ecmaVersion: 'latest', allowHashBang: true, allowReturnOutsideFunction: true, allowAwaitOutsideFunction: true, checkPrivateFields: false };
let tree; try { tree = parse(text, { ...options, sourceType: 'module' }); } catch { tree = parse(text, { ...options, sourceType: 'script' }); }
console.log(JSON.stringify(tree, function (k, v) { return k === 'start' || k === 'end' || k === 'raw' && this.type === 'Literal' ? undefined : typeof v === 'bigint' ? String(v) : v; }));
'''
# Node's own runner hands each result to this reporter. Nothing a test prints gets in here.
JS_REPORT = """export default async function* (events) {
  for await (const { type, data: d } of events) if (type === 'test:stderr') process.stderr.write(d.message); else if (type === 'test:pass' || type === 'test:fail')
    yield JSON.stringify({ id: [d.nesting, d.name, d.line, d.column], name: d.name, pass: type === 'test:pass', odd: d.skip !== undefined || d.todo !== undefined, failure: d.details?.error?.failureType ?? null }) + '\\n';
}
"""
PY_REPORT = """import json, sys, unittest
file, out, rows = sys.argv[1], sys.argv[2], []
class Result(unittest.TestResult):
    def addSuccess(self, test): rows.append([test.id(), 'pass'])
    def addFailure(self, test, error): super().addFailure(test, error); rows.append([test.id(), 'fail'])
    def addError(self, test, error): super().addError(test, error); rows.append([test.id(), 'fail'])
    def addSubTest(self, test, part, error): super().addSubTest(test, part, error); error and rows.append([test.id(), 'fail'])
    def addSkip(self, test, why): rows.append([test.id(), 'odd'])
    def addExpectedFailure(self, test, error): rows.append([test.id(), 'odd'])
    def addUnexpectedSuccess(self, test): rows.append([test.id(), 'odd'])
class Runner:
    def run(self, tests): result = Result(); tests.run(result); return result
sys.argv, sys.path[0] = [file], ''
done = unittest.main(module=None, argv=['test', file], testRunner=Runner, exit=False).result
with open(out, 'w') as f: json.dump(rows, f)
sys.exit(not done.wasSuccessful())
"""


class Stop(Exception):
    """Ends a use with one of REASONS."""


def git(repo, *words, start=subprocess.run, **how):
    env = dict(PATH=os.environ['PATH'], GIT_OPTIONAL_LOCKS='0', GIT_NO_LAZY_FETCH='1', GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null')
    return start(['git', '-C', str(repo), *words], stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, **how)


def version(repo, commit, path):
    got = git(repo, 'cat-file', 'blob', f'{commit}:{path}', stdout=subprocess.PIPE)
    if got.returncode:
        named = not git(repo, 'rev-parse', '--quiet', '--verify', f'{commit}:{path}', stdout=subprocess.DEVNULL).returncode
        raise Stop('not here' if named else 'new file')
    return got.stdout


def units(text, script):
    """Every named function that can be replaced as a whole, or None if the text does not parse."""
    try:
        words = text.decode()
    except UnicodeDecodeError:
        return None
    if script:
        got = subprocess.run(['node', '--expose-internals', '-e', PARSE], input=text, capture_output=True, check=True, env=dict(PATH=os.environ['PATH']))
        return json.loads(got.stdout)
    try:
        tree = ast.parse(words)
    except (SyntaxError, ValueError):
        return None
    lines = [0]
    for x in text.split(b'\n'):
        lines.append(lines[-1] + len(x) + 1)
    out = []
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            first = min([n.lineno, *(d.lineno for d in n.decorator_list)])
            start, end = lines[first - 1], lines[n.end_lineno - 1] + n.end_col_offset
            one = n.body[0]
            body = lines[min([one.lineno, *(d.lineno for d in getattr(one, 'decorator_list', []))]) - 1] + one.col_offset
            if not text[start:lines[n.lineno - 1] + n.col_offset].strip() or n.decorator_list:  # nothing else before it on its line
                out.append(dict(kind='statement', name=n.name, start=start, end=end, body=body, waits=isinstance(n, ast.AsyncFunctionDef)))
    return out


def above(text, start, script):
    """Where the comment right above a function begins. Blank lines end it."""
    head = text[:start]
    line = head.rfind(b'\n') + 1
    if head[line:].strip() not in (b'', b'export', b'export default'):
        return start
    pattern = rb'(?:[ \t]*(?://[^\n]*|/\*(?:[^*]|\*(?!/))*\*/)[ \t]*\n)+\Z' if script else rb'(?:[ \t]*#[^\n]*\n)+\Z'
    found = re.search(pattern, head[:line])
    return found.start() if found else line


def one_function(repo, commit, path):
    """The smallest named function outside which both versions of the file are the same to the byte."""
    suffix = Path(path).suffix
    if suffix not in SCRIPT + PYTHON:
        raise Stop('language')
    script = suffix in SCRIPT
    old, new = version(repo, commit + '^', path), version(repo, commit, path)
    if old == new:
        raise Stop('same')
    before, after = units(old, script), units(new, script)
    if before is None or after is None:
        raise Stop('unreadable')

    def pairs(edge):
        for a in sorted(before, key=lambda u: u['end'] - u['start']):
            for b in after:
                if (a['name'], a['kind']) == (b['name'], b['kind']) and old[a['end']:] == new[b['end']:] and old[:edge(old, a)] == new[:edge(new, b)]:
                    yield a, b
    alone = lambda us, name: sum(u['name'] == name for u in us) == 1
    found = list(pairs(lambda text, u: u['start']))
    for a, b in found:
        if alone(before, a['name']) and alone(after, b['name']):
            return old, new, a, b
    if found:
        raise Stop('twice')
    raise Stop('comment' if any(pairs(lambda text, u: above(text, u['start'], script))) else 'outside')


def blocks(reply):
    """The code blocks of a reply, or the whole reply if there is none. A block that never ends goes on to the end."""
    out, fence = [], None
    for line in reply.replace('\r\n', '\n').split('\n'):
        mark = re.match(r'[ \t]*(`{3,}|~{3,})(.*)$', line)
        if fence is None and mark:
            fence = mark[1]
            out.append([])
        elif fence and mark and mark[1][0] == fence[0] and len(mark[1]) >= len(fence) and not mark[2].strip():
            fence = None
        elif fence:
            out[-1].append(line)
    return ['\n'.join(x) for x in out] or [reply]


def shift(text, start, end, want):
    """A Python function with another indentation. Lines inside a long string stay as they are."""
    lines = text[start:end].split(b'\n')
    have = re.match(rb'[ \t]*', lines[0])[0]
    first, inside = text[:start].count(b'\n') + 1, set()
    for n in ast.walk(ast.parse(text)):
        if isinstance(n, (ast.JoinedStr, ast.Constant)) and (isinstance(n, ast.JoinedStr) or isinstance(n.value, (str, bytes))):
            inside.update(range(n.lineno + 1, n.end_lineno + 1))
    return b'\n'.join(x if first + n in inside or not x.strip() else want + x.removeprefix(have) for n, x in enumerate(lines))


def shape(text, script):
    if not script:
        return ast.dump(ast.parse(text))
    return subprocess.run(['node', '--expose-internals', '-e', SHAPE], input=text, capture_output=True, check=True, env=dict(PATH=os.environ['PATH'])).stdout


def alone(before, after, script):
    """Is there nothing around the function but comments, `export`, or the opening of the class or object that it stands in?"""
    if not script:
        before, after = (re.sub(r'#[^\n]*', '', x).strip() for x in (before, after))
        return not after and bool(re.fullmatch(r'(?:class \w+\s*(?:\([\w., ]*\))?\s*:)?', before))
    before, after = (re.sub(r'//[^\n]*|/\*.*?\*/', '', x, flags=re.S).strip() for x in (before, after))
    word = r'(?:export\s+(?:default\s+)?)?'
    return bool(re.fullmatch(r'[;,\s]*', after) and re.fullmatch(word, before + ' ' if before else '')
                or re.fullmatch(r'[;,\s]*\}[;\s]*', after) and re.fullmatch(word + r'(?:class\b[\w$.\s]*|(?:const|let|var)\s+[\w$]+\s*=\s*)\{', before))


def written(reply, unit, script, indent):
    """The reply's version of the function, as bytes that fit in the old one's place."""
    if script:
        ways = dict(statement=[('', '')], method=[('class X extends Y {\n', '\n}'), ('', '')], property=[('({\n', '\n})'), ('', '')])[unit['kind']]
    else:
        ways = [('', ''), ('if 1:\n', '')]  # the second for a function that is still indented
    found, extra, parts = [], False, blocks(reply)
    for block in parts:
        for head, tail in ways:
            text = (head + block + tail).encode()
            same = [u for u in units(text, script) or [] if (u['name'], u['kind']) == (unit['name'], unit['kind'])]
            same = [u for u in same if not any(v is not u and v['start'] <= u['start'] and u['end'] <= v['end'] for v in same)]  # not one inside another
            if same:
                extra = extra or not alone(text[len(head.encode()):same[0]['start']].decode(), text[same[0]['end']:len(text) - len(tail.encode())].decode(), script)
                found += [text[u['start']:u['end']] if script else shift(text, u['start'], u['end'], indent) for u in same]
                break
    if len(found) != 1:
        raise Stop('several' if found else 'no function')
    if extra or len(parts) > 1:
        raise Stop('form')
    return found[0]


def probe(text, u, script, does):
    """The file with a function that returns nothing, that ends the process, or that never comes back to those who wait for it."""
    if not script:
        indent = re.search(rb'[^\n]*\Z', text[:u['body']])[0]
        do = dict(nothing=b'return', exit=b"__import__('os')._exit(0)", wait=b"await __import__('asyncio').Event().wait()")[does]
        return text[:u['body']] + do + (b'; ' if indent.strip() else b'\n' + indent) + text[u['body']:]
    do, inner = dict(nothing=b'void 0', exit=b'process.exit(0)', wait=b'new Promise(() => {})')[does], text[u['body']:u['stop']]
    if u['block']:
        return text[:u['body'] + 1] + (b' ' if does == 'exit' else b' return ') + do + b';' + text[u['body'] + 1:]
    return text[:u['body']] + (b'(' + do + b', (' + inner + b'))' if does == 'exit' else do) + text[u['stop']:]


def named(text, script):
    """A test file's runner and the tests that the file names, or a reason why no runner can vouch for them."""
    if script:
        got = json.loads(subprocess.run(['node', '--expose-internals', '-e', INSPECT], input=text, capture_output=True, check=True, env=dict(PATH=os.environ['PATH'])).stdout)
        if not got or not got['runner']:
            raise Stop('uncertified')
        if got['unsure'] or got['indirect']:
            raise Stop('uncertain' if got['unsure'] else 'indirect')
        return got['runner'], set(got['names'])
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        raise Stop('uncertified') from None
    nodes, names, classes = list(ast.walk(tree)), [], [n for n in tree.body if isinstance(n, ast.ClassDef)]
    sources = {a.name.split('.')[0] for n in nodes if isinstance(n, ast.Import) for a in n.names} | {(n.module or '').split('.')[0] for n in nodes if isinstance(n, ast.ImportFrom)}

    def loose(n):
        return isinstance(n, ast.Assert) or not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) and any(map(loose, ast.iter_child_nodes(n)))
    if 'unittest' not in sources or sources & {'pytest', 'nose', 'nose2', 'hypothesis'} or loose(tree):
        raise Stop('uncertified')

    def gives(n):  # a test that yields or returns something may hand its work to nobody
        return isinstance(n, (ast.Yield, ast.YieldFrom)) or isinstance(n, ast.Return) and n.value is not None or not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)) and any(map(gives, ast.iter_child_nodes(n)))
    for c in classes:
        names += [(c.name, n.name) for n in c.body if isinstance(n, ast.FunctionDef) and n.name.startswith('test') and not any(map(gives, n.body))]
    every = [n for n in nodes if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith(('test', 'load_tests'))]
    if len(every) != len(names) or len(set(names)) != len(names) or len({c.name for c in classes}) != len(classes):
        raise Stop('uncertain')
    return 'unittest', set(names)


Way = namedtuple('Way', 'folder words')
Run = namedtuple('Run', 'clean passed failed every odd missing rows')  # which tests passed, failed and ran at all, by name, and was one skipped, cancelled or out of time?


def judged(got, want):
    """One run against the true function's."""
    if got is None:
        return 'slow'
    if got.odd or got.every != want.every:
        return 'unsettled'
    if got.clean and got.passed == want.passed:
        return 'pass'
    return 'fails' if got.failed & set(want.passed) else 'unsettled'


def packages_in(folder):
    return [x for x in (folder/'node_modules', *folder.glob('*/node_modules'), *folder.glob('*/*/node_modules')) if x.is_dir()]


class Tree:
    """The commit's tree. Each run gets a throwaway copy of its own, with one file changed, and a home of its own."""

    def __init__(self, repo, commit, path, folder, packages, python):
        self.folder, self.home, self.root, self.clean, self.path, self.python = folder, folder/'home', folder/'tree', folder/'clean', path, python
        self.clean.mkdir()
        (folder/'report.mjs').write_text(JS_REPORT)
        (folder/'report.py').write_text(PY_REPORT)
        with git(repo, 'archive', '--format=tar', commit, start=subprocess.Popen, stdout=subprocess.PIPE) as p:  # never a whole archive on the disk
            broken = None
            try:
                with tarfile.open(fileobj=p.stdout, mode='r|') as t:
                    t.extractall(self.clean, filter='tar')
            except tarfile.TarError as e:
                broken = e
            p.stdout.read()
        if p.returncode:
            raise Stop('not here')
        if broken:
            raise broken
        if packages:
            for x in packages_in(packages):
                place = self.clean/x.relative_to(packages)
                if place.parent.is_dir() and not place.exists():
                    place.symlink_to(x.resolve())
        self.rules = folder/'rules.sb'
        self.rules.write_text(f'''(version 1)
(allow default)
(deny network*)
(deny iokit-open)
(deny signal (target others))
(deny file-write*)
(allow file-write* (subpath {json.dumps(str(self.root))}) (subpath {json.dumps(str(self.home))}) (literal "/dev/null") (literal "/dev/tty") (literal "/dev/dtracehelper"))
(deny process-exec (subpath "/Applications") (subpath {json.dumps(str(Path.home()/'Library/Caches'))}) (literal "/usr/bin/open") (literal "/usr/bin/osascript"))
''')
        names = git(repo, 'diff-tree', '-r', '-z', '--no-commit-id', '--name-only', '--no-renames', commit + '^', commit, stdout=subprocess.PIPE, check=True).stdout.decode().split('\0')
        self.tests = [n for n in names if n and n != path and TEST.search(n) and CODE.search(n) and (self.clean/n).is_file()]
        if not self.tests:
            raise Stop('no test')
        if any(Path(n).suffix not in SCRIPT + PYTHON for n in self.tests):
            raise Stop('test language')
        self.names = {n: named((self.clean/n).read_bytes(), Path(n).suffix in SCRIPT) for n in self.tests}

    def ways(self, test):
        """How a test file may be run: from the tree, then from the nearest package."""
        file, held = self.root/test, self.clean/test
        near = next((d for d in held.parents if (d/'package.json').is_file() or (d/'pyproject.toml').is_file() or d == self.clean), self.clean)
        runner, folders = self.names[test][0], [self.root, self.root/near.relative_to(self.clean)]
        if runner == 'unittest':
            folders += [file.parent.parent, file.parent]  # where the modules under test may lie
        for folder in dict.fromkeys(x for x in folders if x.is_relative_to(self.root)):
            local, out = str(file.relative_to(folder)), self.home/'tests'
            yield Way(folder, dict(node=['node', '--test', f'--test-reporter={self.folder/"report.mjs"}', f'--test-reporter-destination={out}', local],
                                   vitest=['node', str(self.root/'node_modules/vitest/vitest.mjs'), 'run', str(file), '--reporter=json', f'--outputFile={out}'],
                                   unittest=[self.python, str(self.folder/'report.py'), local, str(out)])[runner])

    def fresh(self, text):
        for x in (self.root, self.home):
            if x.exists():
                subprocess.run(['chmod', '-R', 'u+rwX', x], capture_output=True)  # a test may have locked a folder
                shutil.rmtree(x)
        subprocess.run(['cp', '-cR', self.clean, self.root], check=True, capture_output=True)
        self.home.mkdir()
        (self.root/self.path).write_bytes(text)

    def run(self, test, way, text):
        """One run on a fresh copy with this text in the file. None if it takes too long."""
        self.fresh(text)
        env = dict(PATH=os.environ['PATH'], HOME=str(self.home), TMPDIR=str(self.home), LANG='en_US.UTF-8', NO_COLOR='1', PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(way.folder))
        with (self.folder/'output').open('wb') as out:
            p = subprocess.Popen(['sandbox-exec', '-f', str(self.rules), *way.words], cwd=way.folder, stdin=subprocess.DEVNULL, stdout=out, stderr=out, env=env, start_new_session=True)
            try:
                code = p.wait(SECONDS)
            except subprocess.TimeoutExpired:
                return None
            finally:
                try:
                    os.killpg(p.pid, signal.SIGKILL)  # also what the test left behind
                except (ProcessLookupError, PermissionError):
                    pass
                p.wait()
        missing = bool(re.search(r"ERR_MODULE_NOT_FOUND|Cannot find (?:module|package)|ModuleNotFoundError|No module named", (self.folder/'output').read_text(errors='replace')))
        found = self.home/'tests'
        text = found.read_text() if found.exists() else ''
        runner, expected = self.names[test]
        if runner == 'node':
            rows = [json.loads(x) for x in text.splitlines()]
            passed, every = (Counter((*x['id'], x['name']) for x in rows if x['pass'] or k) for k in (False, True))
            failed = {(*x['id'], x['name']) for x in rows if x['failure'] == 'testCodeFailure'}
            seen = [(x['name'], 'skipped' if x['odd'] else 'passed' if x['pass'] else 'out of time' if x['failure'] == 'testTimeoutFailure' else 'cancelled' if x['failure'] == 'cancelledByParent' else 'failed') for x in rows]
            odd, names = any(x['odd'] or x['failure'] not in (None, 'testCodeFailure', 'subtestsFailed') for x in rows), {x['name'] for x in rows if x['pass']}
        elif runner == 'vitest':
            files = json.loads(text)['testResults'] if text else []
            rows = [((*x['ancestorTitles'], x['title']), x['status'], ''.join(x.get('failureMessages') or [])) for f in files for x in f['assertionResults']]
            # vitest reports a test or hook that ran out of time with the first of these words
            passed, late = Counter(i for i, what, _ in rows if what == 'passed'), {i for i, what, why in rows if what == 'failed' and re.match(r'Error: (?:STACK_TRACE_ERROR|(?:Test|Hook) timed out in )', why)}
            failed = {i for i, what, _ in rows if what == 'failed'} - late
            every = Counter(i for i, _, _ in rows)
            seen = [(' > '.join(i), 'out of time' if i in late else what) for i, what, _ in rows]
            odd, names = bool(late) or any(what not in ('passed', 'failed') for _, what, _ in rows) or any(Path(f['name']).resolve() != self.root/test for f in files), {i[-1] for i in passed}
        else:
            rows = json.loads(text or '[]')
            passed, failed = Counter(i for i, what in rows if what == 'pass'), {i for i, what in rows if what == 'fail'}
            every = Counter({i for i, _ in rows})
            seen = [(i, dict(odd='skipped', fail='failed').get(what, 'passed')) for i, what in dict.fromkeys(map(tuple, rows))]
            odd, names = any(what == 'odd' for _, what in rows), {tuple(i.split('.')[-2:]) for i in passed}
        return Run(code == 0 and bool(passed), passed, failed, every, odd or code == 0 and not expected <= names, missing, seen)


def separates(tree, old, new, unit, script):
    """For each changed test file the way in which it passes with the new function, and that run. One file has to fail by name with the old one."""
    good, tells = [], False
    for test in tree.tests:
        why, passed = set(), None
        for way in tree.ways(test):
            a, b = tree.run(test, way, new), tree.run(test, way, new)
            if None in (a, b):
                why.add('slow')
                continue
            if a.clean != b.clean or a.every != b.every:
                raise Stop('unsteady')
            if not a.clean:
                why.add('package' if a.missing else 'new fails')
                continue
            if a.odd or b.odd:
                raise Stop('uncertain')
            passed = test, way, a
            break
        if not passed:
            raise Stop(next(k for k in ('slow', 'package', 'new fails') if k in why))
        good.append(passed)
        runs = [tree.run(test, way, old) for _ in range(2)]
        said = {judged(x, a) for x in runs}
        if said == {'pass'}:
            continue
        if said == {'pass', 'fails'}:
            raise Stop('unsteady')
        if said != {'fails'} or not runs[0].failed & runs[1].failed & set(a.passed):
            raise Stop('old unclear')
        if any(judged(tree.run(test, way, probe(new, unit, script, does)), a) == 'pass' for does in ('nothing', 'exit') + ('wait',) * unit['waits']):
            raise Stop('weak')
        tells = True
    if not tells:
        raise Stop('old passes')
    return good


def kit(folder):
    """A digest of every package below FOLDER's node_modules: where it lies, its name and its version."""
    rows = []

    def walk(place):
        for x in sorted(place.iterdir()) if place.is_dir() else []:
            if x.name.startswith('@') and x.is_dir():
                walk(x)
            elif (x/'package.json').is_file():
                about = json.loads((x/'package.json').read_text())
                rows.append(f"{x.relative_to(folder)} {about.get('name')} {about.get('version')}")
                walk(x/'node_modules')
    for x in packages_in(folder):
        walk(x)
    return dict(packages=len(rows), kit=sha256('\n'.join(sorted(rows)).encode()).hexdigest())


def use(args):
    if args.use == 'kit':
        return kit(args.folder.resolve())
    old, new, a, b = one_function(args.repository, args.commit, args.file)
    script = Path(args.file).suffix in SCRIPT
    if args.use == 'one-function':
        lines = lambda text, u: [text[:u['start']].count(b'\n') + 1, text[:u['end']].count(b'\n') + 1]
        return dict(said='yes', name=a['name'], before=lines(old, a), after=lines(new, b), bytes_before=a['end'] - a['start'], bytes_after=b['end'] - b['start'])
    with tempfile.TemporaryDirectory(prefix='marker-') as folder:
        tree = Tree(args.repository.resolve(), args.commit, args.file, Path(folder).resolve(), args.packages, args.python)
        indent = re.match(rb'[ \t]*', new[b['start']:])[0]
        place = lambda reply: new[:b['start']] + written(reply, b, script, indent) + new[b['end']:]
        for text, u in ((new, b), (old, a)):  # what `mark` would make of the true and of the old function, so that both runs below are its runs too
            try:
                back = place(f"```\n{text[u['start']:u['end']].decode()}\n```")
            except Stop:
                back = None
            if back != text:
                raise Stop('round trip')
        ways, about = separates(tree, old, new, b, script), kit(args.packages) if args.packages else {}
        report = dict(ran=False, tests=[])
        if args.use == 'separates':
            return dict(said='yes', test_files=len(ways), tests=sum(sum(x.passed.values()) for _, _, x in ways)) | about
        try:
            text = place(args.reply.read_text())
            if units(text, script) is None:
                raise Stop('broken')
            if shape(text, script) == shape(old, script):
                raise Stop('unchanged')
            said = []
            for test, way, want in ways:  # all of them, so that the report is whole
                got = tree.run(test, way, text)
                report['ran'] = True
                report['tests'] += [dict(file=test, name=n, result=x) for n, x in got.rows] if got else [dict(file=test, name=None, result='out of time')]
                said.append(judged(got, want))
            for why in ('slow', 'unsettled', 'fails'):
                if why in said:
                    raise Stop('reply slow' if why == 'slow' else why)
        except Stop as why:
            settled = str(why) not in ('reply slow', 'unsettled')
            return (dict(said='fail', silent=str(why) == 'fails') if settled else dict(said='unknown')) | dict(why=REASONS[str(why)]) | about
        finally:
            if args.report:
                args.report.write_text(json.dumps(report, indent=1))
        return dict(said='pass') | about


def command(words):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    does = p.add_subparsers(dest='use', required=True)
    for name in ('one-function', 'separates', 'mark'):
        q = does.add_parser(name)
        q.add_argument('repository', type=Path)
        q.add_argument('commit')
        q.add_argument('file')
        if name == 'mark':
            q.add_argument('reply', type=Path)
            q.add_argument('--report', type=Path)
        if name != 'one-function':
            q.add_argument('--packages', type=lambda x: Path(x).resolve())
            q.add_argument('--python', default=sys.executable)
    does.add_parser('kit').add_argument('folder', type=Path)
    args = p.parse_args(words)
    try:
        out = use(args)
    except Stop as why:
        out = dict(said="can't run" if args.use == 'mark' else 'no', why=REASONS[str(why)])
    except Exception as e:  # its words could name a file or quote one, so only its kind and this script's lines are shown
        lines = [x.lineno for x in traceback.extract_tb(e.__traceback__) if x.filename == __file__]
        raise SystemExit(f'stopped by an unexpected error, {type(e).__name__} at lines {lines}. Its words could quote an item and are not shown') from None
    print(json.dumps(out))


if __name__ == '__main__':
    command(sys.argv[1:])
