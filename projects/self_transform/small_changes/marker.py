"""Is a commit's change one whole function, does its test tell the old one from the new one, and does a reply's function pass that test?

usage: marker.py one-function REPOSITORY COMMIT FILE
       marker.py separates REPOSITORY COMMIT FILE [--packages] [--python PYTHON]
       marker.py mark REPOSITORY COMMIT FILE REPLY.txt [--packages] [--python PYTHON]
Prints one line of JSON: `said`, and a `why` from REASONS. `one-function` also gives the function's name, its lines before and after, and its bytes.
It never prints a file's text, a path, a test's name or what a test wrote. JavaScript (.js .mjs .cjs) and Python only.

The repository is only read. Tests run in a throwaway copy of the commit's tree, made by git archive, in macOS's sandbox: no network, no graphics
processor, no app, no write outside the copy, none of the caller's environment, and at most 60 seconds each. Nothing is installed.
--packages links the repository's own node_modules into the copy, to read. --python names another Python, such as the repository's own.
"""
import argparse
import ast
import json
import os
from pathlib import Path
import re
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
    'old passes': 'the test passes with the old function too',
    'unsteady': 'the same function passes once and fails once',
    'slow': 'a test takes over 60 seconds',
    'no function': 'the reply holds no such function in a form that fits',
    'several': 'the reply holds the function more than once',
    'broken': 'the file does not parse with the reply in it',
    'fails': 'the test fails with the reply',
    'reply slow': 'the test takes over 60 seconds with the reply',
    'fewer': 'fewer tests ran than with the new function',
    'exits': 'the reply can end the process, and the true function cannot, so its pass says nothing',
}
# acorn is part of Node. Units are what can be replaced as a whole, with byte offsets. An `export` before one is not part of it.
PARSE = r'''
const { parse } = require('internal/deps/acorn/acorn/dist/acorn'), text = require('fs').readFileSync(0, 'utf8'), units = [];
const options = { ecmaVersion: 'latest', allowHashBang: true, allowReturnOutsideFunction: true, allowAwaitOutsideFunction: true };
let tree; try { tree = parse(text, { ...options, sourceType: 'module' }); } catch { try { tree = parse(text, { ...options, sourceType: 'script' }); } catch { console.log('null'); process.exit(); } }
const is = n => n && ['FunctionExpression', 'ArrowFunctionExpression'].includes(n.type), key = n => n.computed ? null : (n.key.type === 'PrivateIdentifier' ? '#' : '') + (n.key.name ?? n.key.value);
const at = n => Buffer.byteLength(text.slice(0, n)), add = (kind, name, n) => name && units.push({ kind, name: String(name), start: at(n.start), end: at(n.end) });
const walk = n => {
  if (Array.isArray(n)) return n.forEach(walk);
  if (!n || typeof n.type !== 'string') return;
  if (n.type === 'FunctionDeclaration') add('statement', n.id?.name, n);
  if (n.type === 'VariableDeclaration' && n.declarations.length === 1 && is(n.declarations[0].init)) add('statement', n.declarations[0].id.name, n);
  if (n.type === 'ExpressionStatement' && n.expression.type === 'AssignmentExpression' && is(n.expression.right) && n.expression.left.type === 'MemberExpression' && !n.expression.left.computed) add('statement', n.expression.left.property.name, n);
  if (n.type === 'MethodDefinition' || n.type === 'PropertyDefinition' && is(n.value)) add('method', key(n), n);
  if (n.type === 'Property' && is(n.value)) add('property', key(n), n);
  for (const k in n) if (k !== 'type') walk(n[k]);
};
walk(tree); console.log(JSON.stringify(units));
'''


EXIT = re.compile(rb'\b(?:process\s*\.\s*(?:exit|reallyExit|abort|kill)|sys\s*\.\s*exit|os\s*\.\s*(?:_exit|abort|kill)|SystemExit)\b|(?<![\w.])(?:exit|quit)\s*\(')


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
            if not text[start:lines[n.lineno - 1] + n.col_offset].strip() or n.decorator_list:  # nothing else before it on its line
                out.append(dict(kind='statement', name=n.name, start=start, end=end))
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
        ways = dict(statement=[('', '')], method=[('class X {\n', '\n}'), ('', '')], property=[('({\n', '\n})'), ('', '')])[unit['kind']]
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


class Tree:
    """A throwaway copy of the commit's tree in which one file can be changed and tests can run."""

    def __init__(self, repo, commit, path, folder, packages, python):
        self.home, self.root, self.path, self.python = folder/'home', folder/'tree', path, python
        self.pytest = Path(path).suffix in PYTHON and not subprocess.run([python, '-c', 'import pytest'], capture_output=True, env=dict(PATH=os.environ['PATH'])).returncode
        self.home.mkdir()
        self.root.mkdir()
        with (folder/'tree.tar').open('wb') as f:
            if git(repo, 'archive', '--format=tar', commit, stdout=f).returncode:
                raise Stop('not here')
        with tarfile.open(folder/'tree.tar') as t:
            t.extractall(self.root, filter='tar')
        (folder/'tree.tar').unlink()
        if packages:
            for x in [Path(repo)/'node_modules', *Path(repo).glob('*/node_modules'), *Path(repo).glob('*/*/node_modules')]:
                place = self.root/x.relative_to(repo)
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
        self.tests = [n for n in names if n and n != path and TEST.search(n) and CODE.search(n) and (self.root/n).is_file()]
        if not self.tests:
            raise Stop('no test')
        if any(Path(n).suffix not in SCRIPT + PYTHON for n in self.tests):
            raise Stop('test language')

    def ways(self, test):
        """The commands that may run a test file, and the folders to run them in: the tree, then the nearest package."""
        file = self.root/test
        near = next((d for d in file.parents if (d/'package.json').is_file() or (d/'pyproject.toml').is_file() or d == self.root), self.root)
        for folder in dict.fromkeys((self.root, near)):
            local = str(file.relative_to(folder))
            if file.suffix in SCRIPT:
                yield folder, ['node', '--test', '--test-reporter=tap', local]
            else:
                if self.pytest:
                    yield folder, [self.python, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', local]
                yield folder, [self.python, '-m', 'unittest', local]
                text = file.read_text(errors='replace')
                if '__main__' in text or not re.search(r'^\s*(?:async )?def test|^\s*(?:import|from) (?:unittest|pytest)\b', text, re.M):  # else a plain run would only define the tests, and pass
                    yield folder, [self.python, local]

    def run(self, way):
        """Does the test pass, how many tests ran, and does its output speak of a missing package? None if it takes too long."""
        folder, words = way
        env = dict(PATH=os.environ['PATH'], HOME=str(self.home), TMPDIR=str(self.home), LANG='en_US.UTF-8', NO_COLOR='1', PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(folder))
        with (self.home.parent/'output').open('w+b') as f:
            p = subprocess.Popen(['sandbox-exec', '-f', str(self.rules), *words], cwd=folder, stdin=subprocess.DEVNULL, stdout=f, stderr=f, env=env, start_new_session=True)
            try:
                code = p.wait(SECONDS)
            except subprocess.TimeoutExpired:
                code = None
            finally:
                try:
                    os.killpg(p.pid, signal.SIGKILL)  # also what the test left behind
                except (ProcessLookupError, PermissionError):
                    pass
                p.wait()
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 200_000))
            text = f.read().decode('utf-8', 'replace')
        if code is None:
            return None
        ran = re.findall(r'^# pass (\d+)$|^Ran (\d+) tests? in |^(\d+) passed', text, re.M)
        return code == 0, max((int(x) for y in ran for x in y if x), default=0), bool(re.search(r"ERR_MODULE_NOT_FOUND|Cannot find (?:module|package)|ModuleNotFoundError|No module named", text))

    def put(self, text):
        (self.root/self.path).write_bytes(text)


def separates(tree, old, new):
    """For each changed test file the way in which it passes twice with the new function, and how many tests pass. With the old one, one of the files has to fail twice."""
    good, bad, missing = [], False, False
    for test in tree.tests:
        slow, passed = False, None
        for way in tree.ways(test):
            tree.put(new)
            a = tree.run(way)
            if a is None or not a[0]:
                slow, missing = slow or a is None, missing or bool(a and a[2])
                continue
            b = tree.run(way)
            tree.put(old)
            c, d = tree.run(way), tree.run(way)
            if None in (b, c, d):
                slow = True
                continue
            if not b[0] or c[0] != d[0]:
                raise Stop('unsteady')
            passed = passed or (way, a[1], False)
            if not c[0]:  # a way that runs nothing passes with both, so the first way that tells them apart counts
                passed = way, a[1], True
                break
        if not passed:
            raise Stop('slow' if slow else 'package' if missing else 'new fails')
        good.append(passed[:2])
        bad = bad or passed[2]
    if not bad:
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
        ways = separates(tree, old, new)
        if args.use == 'separates':
            return dict(said='yes', test_files=len(ways), tests=sum(n for _, n in ways))
        try:
            indent = re.match(rb'[ \t]*', new[b['start']:])[0]
            mine = written(args.reply.read_text(), b, script, indent)
            text = new[:b['start']] + mine + new[b['end']:]
            if units(text, script) is None:
                raise Stop('broken')
            tree.put(text)
            for way, count in ways:
                got = tree.run(way)
                if got is None:
                    raise Stop('reply slow')
                if not got[0]:
                    raise Stop('fails')
                if got[1] < count:
                    raise Stop('fewer')
            if EXIT.search(mine) and not EXIT.search(new[b['start']:b['end']]):
                raise Stop('exits')
        except Stop as why:
            return dict(said='fail', why=REASONS[str(why)])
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
