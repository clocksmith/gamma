"""Is a commit's change one whole function, does its test tell the old one from the new one, and does a reply's function pass that test?

usage: marker.py one-function REPOSITORY COMMIT FILE
       marker.py separates REPOSITORY COMMIT FILE [--packages] [--python PYTHON]
       marker.py mark REPOSITORY COMMIT FILE REPLY.txt [--packages] [--python PYTHON]
Prints one line of JSON: `said`, and a `why` from REASONS. `one-function` also gives the function's name, its lines before and after, and its bytes.
It never prints a file's text, a path, a test's name or what a test wrote. JavaScript (.js .mjs .cjs) and Python only.

The repository is only read. Tests run in a throwaway copy of the commit's tree, made by git archive, in macOS's sandbox: no network, no graphics
processor, no app, no write outside the copy, none of the caller's environment, and at most 60 seconds each. Every run gets a fresh copy and a
fresh home. Nothing is installed.

An exit without an error is not enough for a pass. The run also has to show what the true function's run showed: as many passed tests, or for a
plain script its own end or else its last printed line. `separates` tries that evidence on the test itself: a function that ends the process at
once and one that does nothing must both miss.
--packages links the repository's own node_modules into the copy, to read. --python names another Python, such as the repository's own.
"""
import argparse
import ast
from collections import namedtuple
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
    'package': 'the test does not pass with the new function, and a package is missing',
    'new fails': 'the test does not pass with the new function',
    'uncertain': 'the test passes, but nothing shows that all of its tests ran to their end',
    'weak': 'the test also passes with a function that does nothing, or that ends the process at once',
    'round trip': 'the true or the old function does not come back whole from a code block',
    'old passes': 'the test passes with the old function too',
    'unsteady': 'the same function passes once and fails once',
    'slow': 'a test takes over 60 seconds',
    'no function': 'the reply holds no such function in a form that fits',
    'several': 'the reply holds the function more than once',
    'broken': 'the file does not parse with the reply in it',
    'fails': 'the test fails with the reply',
    'reply slow': 'the test takes over 60 seconds with the reply',
    'unfinished': 'with the reply the test ends without an error before all of it has run',
    'unclear': 'the test ends without an error, but its last line differs from the one with the new function',
}
# acorn is part of Node. Units are what can be replaced as a whole, with byte offsets. An `export` before one is not part of it.
PARSE = r'''
const { parse } = require('internal/deps/acorn/acorn/dist/acorn'), text = require('fs').readFileSync(0, 'utf8'), units = [];
const options = { ecmaVersion: 'latest', allowHashBang: true, allowReturnOutsideFunction: true, allowAwaitOutsideFunction: true, checkPrivateFields: false };
let tree; try { tree = parse(text, { ...options, sourceType: 'module' }); } catch { try { tree = parse(text, { ...options, sourceType: 'script' }); } catch { console.log('null'); process.exit(); } }
const is = n => n && ['FunctionExpression', 'ArrowFunctionExpression'].includes(n.type), key = n => n.computed ? null : (n.key.type === 'PrivateIdentifier' ? '#' : '') + (n.key.name ?? n.key.value);
const at = n => Buffer.byteLength(text.slice(0, n)), add = (kind, name, n, f) => name && units.push({ kind, name: String(name), start: at(n.start), end: at(n.end), body: at(f.body.start), stop: at(f.body.end), block: f.body.type === 'BlockStatement' });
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


class Stop(Exception):
    """Ends a use with one of REASONS."""


def git(repo, *words, **how):
    env = dict(PATH=os.environ['PATH'], GIT_OPTIONAL_LOCKS='0', GIT_NO_LAZY_FETCH='1', GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL='/dev/null')
    return subprocess.run(['git', '-C', str(repo), *words], stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, **how)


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
                out.append(dict(kind='statement', name=n.name, start=start, end=end, body=body))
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


def written(reply, unit, script, indent):
    """The reply's version of the function, as bytes that fit in the old one's place."""
    if script:
        ways = dict(statement=[('', '')], method=[('class X extends Y {\n', '\n}'), ('', '')], property=[('({\n', '\n})'), ('', '')])[unit['kind']]
    else:
        ways = [('', ''), ('if 1:\n', '')]  # the second for a function that is still indented
    found = []
    for block in blocks(reply):
        for head, tail in ways:
            text = (head + block + tail).encode()
            same = [u for u in units(text, script) or [] if (u['name'], u['kind']) == (unit['name'], unit['kind'])]
            same = [u for u in same if not any(v is not u and v['start'] <= u['start'] and u['end'] <= v['end'] for v in same)]  # not one inside another
            if same:
                found += [text[u['start']:u['end']] if script else shift(text, u['start'], u['end'], indent) for u in same]
                break
    if len(found) != 1:
        raise Stop('several' if found else 'no function')
    return found[0]


def probe(text, u, script, quits):
    """The file with a function that ends the process at once, or that does nothing and, if it is waited for, never comes back."""
    if not script:
        indent = re.search(rb'[^\n]*\Z', text[:u['body']])[0]
        do = b"__import__('os')._exit(0)" if quits else b'return'
        return text[:u['body']] + do + (b'; ' if indent.strip() else b'\n' + indent) + text[u['body']:]
    do, inner = b'process.exit(0)' if quits else b'new Promise(() => {})', text[u['body']:u['stop']]
    if u['block']:
        return text[:u['body'] + 1] + (b' ' if quits else b' return ') + do + b';' + text[u['body'] + 1:]
    return text[:u['body']] + (b'(' + do + b', (' + inner + b'))' if quits else do) + text[u['stop']:]


Way = namedtuple('Way', 'folder words kind')  # kind: tap, unittest, pytest or plain
Run = namedtuple('Run', 'clean count sure end last missing')
JS_END = """if (process.argv[1] === process.env.MARKER_TEST) process.once('beforeExit', () => require('fs').writeFileSync(process.env.MARKER_END, ''));"""  # process.exit() skips this event
PY_END = """import os, runpy, sys
end, file = os.environ['MARKER_END'], sys.argv[1]
sys.argv, sys.path[0] = [file], os.path.dirname(os.path.abspath(file))
runpy.run_path(file, run_name='__main__')
open(end, 'w').close()
"""


def intended(text):
    """The tests that a Python file defines, as (class or '', name)."""
    out = set()

    def walk(node, name):
        for n in ast.iter_child_nodes(node):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if n.name.startswith('test'):
                    out.add((name, n.name))
            else:
                walk(n, n.name if isinstance(n, ast.ClassDef) else name)
    walk(ast.parse(text), '')
    return out


def idle(text):
    """Does the file define a test function that nothing in it names again?"""
    names = re.findall(r'\b(?:function\*?|def|const|let|var)\s+([tT]est\w*)', text)
    return any(len(re.findall(rf'(?<![\w$]){re.escape(n)}(?![\w$])', text)) == 1 for n in names)


def judged(got, want):
    """One run against the true function's."""
    if got is None:
        return 'slow'
    if not got.clean:
        return 'fails'
    if got.count < want.count or want.end and not got.end:
        return 'unfinished'
    return 'pass' if want.count or want.end or got.last == want.last else 'unclear'


class Tree:
    """The commit's tree. Each run gets a throwaway copy of its own, with one file changed, and a home of its own."""

    def __init__(self, repo, commit, path, folder, packages, python):
        self.folder, self.home, self.root, self.clean, self.path, self.python = folder, folder/'home', folder/'tree', folder/'clean', path, python
        self.pytest = Path(path).suffix in PYTHON and not subprocess.run([python, '-c', 'import pytest'], capture_output=True, env=dict(PATH=os.environ['PATH'])).returncode
        self.clean.mkdir()
        (folder/'end.cjs').write_text(JS_END)
        (folder/'end.py').write_text(PY_END)
        with (folder/'tree.tar').open('wb') as f:
            if git(repo, 'archive', '--format=tar', commit, stdout=f).returncode:
                raise Stop('not here')
        with tarfile.open(folder/'tree.tar') as t:
            t.extractall(self.clean, filter='tar')
        (folder/'tree.tar').unlink()
        if packages:
            for x in [Path(repo)/'node_modules', *Path(repo).glob('*/node_modules'), *Path(repo).glob('*/*/node_modules')]:
                place = self.clean/x.relative_to(repo)
                if x.is_dir() and place.parent.is_dir() and not place.exists():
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

    def ways(self, test):
        """How a test file may be run: from the tree, then from the nearest package."""
        file, held = self.root/test, self.clean/test
        near = next((d for d in held.parents if (d/'package.json').is_file() or (d/'pyproject.toml').is_file() or d == self.clean), self.clean)
        for folder in dict.fromkeys((self.root, self.root/near.relative_to(self.clean))):
            local = str(file.relative_to(folder))
            if file.suffix in SCRIPT:
                yield Way(folder, ['node', '--test', '--test-reporter=tap', local], 'tap')
                yield Way(folder, ['node', local], 'plain')
            else:
                if self.pytest:
                    yield Way(folder, [self.python, '-m', 'pytest', '-v', '--color=no', '-p', 'no:cacheprovider', local], 'pytest')
                yield Way(folder, [self.python, '-m', 'unittest', '-v', local], 'unittest')
                if not any(c for c, _ in intended(held.read_bytes())):  # a plain run would only define them
                    yield Way(folder, [self.python, str(self.folder/'end.py'), local], 'plain')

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
        file, end = self.root/test, self.home/'end'
        env = dict(PATH=os.environ['PATH'], HOME=str(self.home), TMPDIR=str(self.home), LANG='en_US.UTF-8', NO_COLOR='1', PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(way.folder), MARKER_END=str(end))
        if way.kind == 'plain' and file.suffix in SCRIPT:
            env |= dict(NODE_OPTIONS='--require ' + json.dumps(str(self.folder/'end.cjs')), MARKER_TEST=str(file))
        with (self.folder/'out').open('wb') as out, (self.folder/'errors').open('wb') as errors:
            p = subprocess.Popen(['sandbox-exec', '-f', str(self.rules), *way.words], cwd=way.folder, stdin=subprocess.DEVNULL, stdout=out, stderr=errors, env=env, start_new_session=True)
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
        out, errors = ((self.folder/x).read_text(errors='replace') for x in ('out', 'errors'))
        missing = bool(re.search(r"ERR_MODULE_NOT_FOUND|Cannot find (?:module|package)|ModuleNotFoundError|No module named", out + errors))
        count, sure, last = 0, False, ''
        if way.kind == 'tap':
            number = lambda k: int((re.findall(rf'^# {k} (\d+)$', out, re.M) or ['0'])[-1])
            names = re.findall(r'^\s*ok \d+ - (.*)$', out, re.M)
            plain = len(names) == 1 and Path(names[0]).name == file.name  # a file without tests is reported as one test
            count, last = 0 if plain else number('pass'), '' if plain else 'has tests'
            sure = count > 0 and not number('skipped') + number('todo') + number('cancelled')
        elif way.kind == 'plain':
            sure, last = True, (out.strip().split('\n') or [''])[-1].strip()
        else:
            if way.kind == 'pytest':
                seen = [(c or '', n) for c, n in re.findall(r'^\S+?\.py::(?:(?:\w+::)*(\w+)::)?(\w+)(?:\[.*\])? PASSED', out, re.M)]
                other = re.search(r'\b(?:skipped|xfailed|xpassed|deselected)\b', (out.strip().split('\n') or [''])[-1])
            else:
                seen = [((d.removesuffix('.' + n)).split('.')[-1], n) for n, d in re.findall(r'^(test\w*) \(([\w.]+)\)', errors, re.M)]
                other = (errors.strip().split('\n') or [''])[-1] != 'OK'
            count = 0 if way.kind == 'unittest' and other else len(seen)  # unittest names a test when it starts
            sure = count > 0 and not other and intended((self.clean/test).read_bytes()) <= set(seen)
        text = (self.clean/test).read_text(errors='replace')
        if way.kind in ('tap', 'plain'):
            sure = sure and not idle(text)
        return Run(code == 0, count, sure, way.kind == 'plain' and end.exists(), last, missing)


def separates(tree, old, new, unit, script):
    """For each changed test file the way in which it surely passes with the new function, and that run. One file has to miss with the old one."""
    good, tells = [], False
    for test in tree.tests:
        why, passed = set(), None
        for way in tree.ways(test):
            a, b = tree.run(test, way, new), tree.run(test, way, new)
            if None in (a, b):
                why.add('slow')
                continue
            if not a.clean or not b.clean:
                if a.clean != b.clean:
                    raise Stop('unsteady')
                why.add('package' if a.missing else 'new fails')
                continue
            if not a.sure or not b.sure or (a.count, a.end) != (b.count, b.end) or not a.count and not a.end and (not a.last or a.last != b.last):
                why.add('uncertain')
                if way.kind == 'tap' and a.last:  # as a plain script it would hide what was skipped
                    break
                continue
            c, d = (judged(tree.run(test, way, old), a) for _ in range(2))
            if c != d:
                raise Stop('unsteady')
            if c == 'unclear':
                why.add('uncertain')
                continue
            if c != 'pass':
                tried = [tree.run(test, way, probe(new, unit, script, quits)) for quits in (True, False)]
                wants = [a] + [a._replace(end=False)] * (way.kind == 'plain' and a.last != '' and a.last == b.last)  # its end may not be enough, but its last line
                a = next((want for want in wants if all(judged(x, want) != 'pass' for x in tried)), None)
                if a is None:
                    raise Stop('weak')
                tells = True
            passed = test, way, a
            break
        if not passed:
            raise Stop(next(k for k in ('uncertain', 'slow', 'package', 'new fails') if k in why))
        good.append(passed)
    if not tells:
        raise Stop('old passes')
    return good


def use(args):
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
        ways = separates(tree, old, new, b, script)
        if args.use == 'separates':
            return dict(said='yes', test_files=len(ways), tests=sum(x.count for _, _, x in ways))
        try:
            text = place(args.reply.read_text())
            if units(text, script) is None:
                raise Stop('broken')
            for test, way, want in ways:
                said = judged(tree.run(test, way, text), want)
                if said != 'pass':
                    raise Stop('reply slow' if said == 'slow' else said)
        except Stop as why:
            return dict(said="can't run" if str(why) == 'unclear' else 'fail', why=REASONS[str(why)])
        return dict(said='pass')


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
        if name != 'one-function':
            q.add_argument('--packages', action='store_true')
            q.add_argument('--python', default=sys.executable)
    args = p.parse_args(words)
    try:
        out = use(args)
    except Stop as why:
        out = dict(said="can't run" if args.use == 'mark' else 'no', why=REASONS[str(why)])
    except Exception:  # its words could name a file or quote one
        raise SystemExit('stopped by an unexpected error, which is not shown because it could name a file or quote an item') from None
    print(json.dumps(out))


if __name__ == '__main__':
    command(sys.argv[1:])
