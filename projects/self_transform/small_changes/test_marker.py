"""marker.py on made-up repositories. No item is opened. Needs git, Node and macOS's sandbox. usage: python3 test_marker.py

Set KIT to a folder whose node_modules holds vitest to try that runner too.
"""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import types
import unittest
from unittest import mock

import marker

JS = '''// SECRET shapes, é
export const area = (a, b) => a + b;

/** The way around. */
export function around(a, b) {
  const twice = x => x + x;
  return twice(a) + twice(b);
}

export class Box {
  constructor(a) { this.a = a; }
  volume() {
    return this.a * this.a;
  }
}
export const tools = {
  half(x) { return x / 3; },
  name: 'é',
};
'''
JS_TEST = '''import test from 'node:test';
import assert from 'node:assert/strict';
import { area, around, Box, tools } from '../src/shapes.mjs';
test('SECRET area', () => assert.equal(area(2, 5), 10));
test('SECRET rest', () => { assert.equal(around(1, 2), 6); assert.equal(typeof new Box(3).volume(), 'number'); });
'''
PY = '''"""SECRET"""


def plain(x):
    return x


class Shop:
    rate = 2

    def price(self, n):
        self.text = """What n cost.

        Two lines."""
        return n + self.rate
'''
PY_TEST = '''import unittest
from shop import Shop


class T(unittest.TestCase):
    def test_price(self):
        shop = Shop()
        self.assertEqual(shop.price(5), 10)
        self.assertIn('\\n\\n        Two', shop.text)
'''
FENCE = '```'


class Marker(unittest.TestCase):
    def repo(self, before, after, path='src/shapes.mjs', tests=None):
        """A repository with two commits. The second changes the file, and adds or changes the tests."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name).resolve()/'SECRET-repo'
        root.mkdir()
        git = lambda *w: subprocess.run(['git', '-C', str(root), '-c', 'user.name=x', '-c', 'user.email=x@x', '-c', 'commit.gpgsign=false', '-c', 'gc.auto=0', '-c', 'maintenance.auto=false', *w], check=True, capture_output=True)
        git('init', '-q')
        for text, more in ((before, {'package.json': '{"type": "module"}\n'}), (after, {'tests/shapes.test.mjs': JS_TEST} if tests is None else tests)):
            for name, body in ({path: text} | more).items():
                if body is None:
                    continue
                (root/name).parent.mkdir(parents=True, exist_ok=True)
                (root/name).write_text(body)
            git('add', '-A')
            git('commit', '-q', '--allow-empty', '-m', 'SECRET')
        return root

    def use(self, use, repo, *more, path='src/shapes.mjs', reply=None):
        before = {p: p.stat().st_mtime_ns for p in repo.rglob('*')}
        if reply is not None:
            file = repo.parent/'reply.txt'
            file.write_text(reply)
            more = (str(file), *more)
        out, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(errors):
            marker.command([use, str(repo), 'HEAD', path, *more])
        self.assertNotIn('SECRET', out.getvalue() + errors.getvalue())
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in repo.rglob('*')})  # nothing in the repository changed
        got = json.loads(out.getvalue())
        if 'why' in got:
            self.assertIn(got['why'], marker.REASONS.values())
            got['why'] = next(k for k, v in marker.REASONS.items() if v == got['why'])
        return got

    def change(self, old, new, **how):
        self.assertEqual(JS.count(old), 1)
        return self.repo(JS, JS.replace(old, new), **how)

    def test_one_function(self):
        for old, new, name, lines in (('a + b;', 'a * b;', 'area', [2, 2]), ('x + x', '2 * x', 'twice', [6, 6]), ('return twice(a) + twice(b);', 'return 2 * (a + b);', 'around', [5, 8]),
                                      ('this.a * this.a;', 'this.a ** 3;', 'volume', [12, 14]), ('x / 3', 'x / 2', 'half', [17, 17])):
            got = self.use('one-function', self.change(old, new))
            self.assertEqual((got['said'], got['name'], got['before'], got['after'], got['bytes_after'] - got['bytes_before']), ('yes', name, lines, lines, len(new) - len(old)))
        both = self.repo(JS, JS.replace('const twice = x => x + x;\n', 'const twice = x => 2 * x;\n  // more\n').replace('twice(a) +', 'twice(a)  +'))
        got = self.use('one-function', both)  # two places in one function
        self.assertEqual((got['name'], got['before'], got['after']), ('around', [5, 8], [5, 9]))

    def test_why_not(self):
        no = lambda repo, **how: self.use('one-function', repo, **how)
        self.assertEqual(no(self.repo(JS, JS.replace('a + b;', 'a * b;').replace('x / 3', 'x / 2'))), dict(said='no', why='outside'))
        self.assertEqual(no(self.change("name: 'é'", "name: 'e'"))['why'], 'outside')
        self.assertEqual(no(self.change('const area =', 'const surface ='))['why'], 'outside')
        self.assertEqual(no(self.repo(JS, JS.replace('The way around.', 'All sides.').replace('twice(a) +', '2 * a +')))['why'], 'comment')
        self.assertEqual(no(self.repo(JS, JS.replace('a + b;', 'a * b;').replace('export const area', '// The surface.\nexport const area')))['why'], 'comment')
        self.assertEqual(no(self.change('half(x) { return x / 3; },', 'half(x) { return x / 2; },\n  around(x) { return x; },'))['why'], 'outside')
        self.assertEqual(no(self.repo(JS + 'export class C { volume() { return 1; } }\n', JS + 'export class C { volume() { return 2; } }\n'))['why'], 'twice')
        self.assertEqual(no(self.change('a + b;', 'a * ;'))['why'], 'unreadable')
        self.assertEqual(no(self.repo(JS, JS))['why'], 'same')
        self.assertEqual(no(self.repo(None, JS))['why'], 'new file')
        self.assertEqual(no(self.repo('a', 'b', path='a.rs'), path='a.rs')['why'], 'language')

    def test_separates(self):
        repo = self.change('a + b;', 'a * b;')
        self.assertEqual(self.use('separates', repo), dict(said='yes', test_files=1, tests=2))
        why = lambda tests, **how: self.use('separates', self.change('a + b;', 'a * b;', tests=tests), **how)
        self.assertEqual(why({}), dict(said='no', why='no test'))
        self.assertEqual(why({'tests/data.json': '{}'})['why'], 'no test')
        self.assertEqual(why({'tests/a.test.ts': 'let a: number = 1;'})['why'], 'test language')
        self.assertEqual(why({'tests/shapes.test.mjs': JS_TEST.replace('10', '11')})['why'], 'new fails')
        self.assertEqual(why({'tests/shapes.test.mjs': JS_TEST.replace('area(2, 5), 10', 'area(2, 2), 4')})['why'], 'old passes')
        self.assertEqual(why({'tests/shapes.test.mjs': "import 'SECRET-package';\n" + JS_TEST})['why'], 'package')
        plain = "import { area } from '../src/shapes.mjs';\nif (area(2, 5) !== 10) throw Error('SECRET');\n"
        self.assertEqual(why({'tests/plain.mjs': plain}), dict(said='no', why='uncertified'))
        self.assertEqual(why({'tests/plain.mjs': plain, 'tests/shapes.test.mjs': JS_TEST})['why'], 'uncertified')
        same = JS_TEST.replace('area(2, 5), 10', 'area(2, 2), 4')
        self.assertEqual(why({'tests/same.test.mjs': same, 'tests/shapes.test.mjs': JS_TEST}), dict(said='yes', test_files=2, tests=4))
        run, runs = marker.Tree.run, []

        def second_fails(*how):
            runs.append(run(*how))
            return runs[-1]._replace(clean=False) if len(runs) == 2 else runs[-1]
        with mock.patch.object(marker.Tree, 'run', second_fails):
            self.assertEqual(why({'tests/shapes.test.mjs': JS_TEST})['why'], 'unsteady')

    def test_slow(self):
        before, marker.SECONDS = marker.SECONDS, 1.5
        try:
            repo = self.change('a + b;', 'a * b;', tests={'tests/slow.test.mjs': "import test from 'node:test';\ntest('a', () => new Promise(r => setTimeout(r, 9000)));\n"})
            self.assertEqual(self.use('separates', repo)['why'], 'slow')
            repo = self.change('a + b;', 'a * b;')
            begin = time.monotonic()
            self.assertEqual(self.use('mark', repo, reply='const area = (a, b) => { for (;;); };'), dict(said='unknown', why='reply slow'))
            with self.planted("not in ('reply slow', 'unsettled')", "not in ('unsettled',)"):
                marker.command.__globals__['SECONDS'] = 1.5
                self.assertEqual(self.use('mark', repo, reply='const area = (a, b) => { for (;;); };')['said'], 'fail')
            self.assertLess(time.monotonic() - begin, 15)
        finally:
            marker.SECONDS = before

    def test_packages(self):
        repo = self.change('a + b;', 'a * b;', tests={'tests/shapes.test.mjs': "import 'made-up';\n" + JS_TEST, '.gitignore': 'node_modules\n'})
        (repo/'node_modules/made-up').mkdir(parents=True)
        (repo/'node_modules/made-up/package.json').write_text('{"name": "made-up", "type": "module", "exports": "./i.js"}')
        (repo/'node_modules/made-up/i.js').write_text("import fs from 'node:fs'; let wrote = true; try { fs.writeFileSync(new URL('./x', import.meta.url), ''); } catch { wrote = false; } if (wrote) throw Error();")
        self.assertEqual(self.use('separates', repo)['why'], 'package')
        self.assertEqual(self.use('separates', repo, '--packages', str(repo))['said'], 'yes')

    def test_marks(self):
        repo = self.change('a + b;', 'a * b;')
        mark = lambda reply: self.use('mark', repo, reply=reply)
        for good in ('```js\nconst area = (a, b) => b * a;\n```', 'Here:\n\n```js\nexport const area = (a, b) => {\n  return a * b;\n};\n```\nDone.', 'function area(a, b) { return a * b; }',
                     '~~~\nexport function area(a, b) { return a * b; }\n~~~', '```js\nconst area = (a, b) => a * b;', '```js\n// The surface.\nexport const area = (a, b) => a * b; // done\n```',
                     '```js\nfunction area(a, b) { const area = () => a * b; return area(); }\n```'):
            self.assertEqual(mark(good), dict(said='pass'), good)
        for bad, why in (('```js\nconst area = (a, b) => a - b;\n```', 'fails'), ('```js\nconst surface = (a, b) => a * b;\n```', 'no function'), ('```js\nconst area = (a, b) => a * ;\n```', 'no function'), ('', 'no function'),
                         ('function area(a, b) { with ({}) { return a * b; } }', 'broken'),
                         ('```js\nconst area = (a, b) => a * b;\n```\n```js\nconst area = (a, b) => b * a;\n```', 'several'), ('```js\nconst area = (a, b) => multiply(a, b);\nconst multiply = (a, b) => a * b;\n```', 'form'),
                         ('```js\nconst area = (a, b) => a * b;\nconst spare = 1;\n```', 'form'), ('```js\nconst area = (a, b) => a * b;\n```\n```sh\nnode x\n```', 'form'), ('```js\nimport x from "y";\nconst area = (a, b) => a * b;\n```', 'form'), ('```js\nconst area = (a, b) => a * b;\narea(2, 3);\n```', 'form')):
            self.assertEqual(mark(bad), dict(said='fail', silent=why == 'fails', why=why), bad)

    def shop(self, test, **how):
        return self.repo(PY, PY.replace('n + self.rate', 'n * self.rate'), path='shop.py', tests={'tests/test_shop.py': test}, **how)

    def planted(self, *change, blind=False, places=1):
        """The marker with a fault planted in it. `blind` also takes away the probe that would show some faults on its own."""
        text = Path(marker.__file__).read_text()
        self.assertEqual(text.count(change[0]), places, change[0])
        text = text.replace("('nothing', 'exit') +", "('nothing',) +") if blind else text
        faulty = types.ModuleType('faulty')
        exec(compile(text.replace(*change), 'faulty', 'exec'), faulty.__dict__)
        return mock.patch.object(marker, 'command', faulty.command)

    def flag(self, old, new, test, more=''):
        """A function that says yes or no, and one node:test file."""
        head = f"import test from 'node:test';\nimport assert from 'node:assert/strict';\nimport {{ flag }} from '../src/shapes.mjs';\n{more}"
        return self.repo(JS + old, JS + new, tests={'tests/flag.test.mjs': head + test})

    def test_an_early_end_is_no_pass(self):
        repo = self.change('a + b;', 'a * b;', tests={'tests/shapes.test.mjs': JS_TEST.replace('assert.equal(around', 'area(7, 7); assert.equal(around')})
        for reply in ('process.exit(0)', 'a === 7 ? process.exit(0) : a * b'):  # at once, or in the last test alone
            self.assertEqual(self.use('mark', repo, reply=f'const area = (a, b) => {reply};'), dict(said='unknown', why='unsettled'))
        with self.planted("    if got.odd or got.every != want.every:\n", "    if got.clean:\n        return 'pass'\n    if got.odd or got.every != want.every:\n", blind=True):
            self.assertEqual(self.use('mark', repo, reply='const area = (a, b) => a === 7 ? process.exit(0) : a * b;')['said'], 'pass')
        for reply, said in (('__import__("os")._exit(0)', 'unknown'), ('raise SystemExit', 'fail')):  # unittest catches the second, and the test fails by name
            self.assertEqual(self.use('mark', self.shop(PY_TEST), path='shop.py', reply='def price(self, n):\n    ' + reply)['said'], said)

    def test_a_function_that_returns_nothing(self):
        """An empty function is one that returns undefined, and not a Promise, which counts as true."""
        old, new = 'export function flag(n) {\n  return n > 0;\n}\n', 'export function flag(n) {\n  return n >= 0;\n}\n'
        sound = self.flag(old, new, "test('a', () => assert.ok(flag(0)));\n")
        empty = self.flag('export function flag(n) {\n  return n;\n}\n', 'export function flag(n) {\n  if (n) return;\n}\n', "test('a', () => assert.equal(flag(1), undefined));\n")
        ask = lambda repo: self.use('separates', repo).get('why')
        self.assertEqual((ask(sound), ask(empty)), (None, 'weak'))
        with self.planted("dict(nothing=b'void 0'", "dict(nothing=b'new Promise(() => {})'"):
            self.assertEqual((ask(sound), ask(empty)), ('weak', None))

    def test_a_function_that_never_comes_back(self):
        old = 'export async function flag(n) {\n  return n > 0;\n}\n'
        ask = lambda body: self.use('separates', self.flag(old, old.replace('>', '>='), body)).get('why')
        self.assertEqual(ask("test('a', async () => assert.ok(await flag(0)));\n"), None)
        loose = "test('a', async t => { await new Promise(done => { flag(0).then(x => { if (!x) done(assert.fail()); }); setTimeout(done, 50); }); });\n"
        self.assertEqual(ask(loose.replace('if (!x) done(assert.fail());', 'try { assert.ok(x); done(); } catch (e) { done(Promise.reject(e)); }')), 'weak')
        with self.planted(" + ('wait',) * unit['waits']", ''):
            self.assertNotEqual(ask(loose.replace('if (!x) done(assert.fail());', 'try { assert.equal(x ?? false, true); done(); } catch (e) { done(Promise.reject(e)); }')), 'weak')

    def test_the_old_function_has_to_fail(self):
        """It may not just skip the test or run out of time, and a reply may not skip one test and pass another."""
        old, new = 'export function flag(n) {\n  return n > 0;\n}\n', 'export function flag(n) {\n  return n >= 0;\n}\n'
        skips = self.flag(old, new, "test('a', t => { if (!flag(0)) t.skip(); });\n")
        self.assertEqual(self.use('separates', skips)['why'], 'old unclear')
        with self.planted("        if said != {'fails'} or not runs[0].failed & runs[1].failed & set(a.passed):\n            raise Stop('old unclear')\n", ''):
            self.assertNotEqual(self.use('separates', skips).get('why'), 'old unclear')
        before, marker.SECONDS = marker.SECONDS, 2
        try:
            self.assertEqual(self.use('separates', self.flag(old, new, "test('a', () => { while (!flag(0)); });\n"))['why'], 'old unclear')
        finally:
            marker.SECONDS = before
        self.assertEqual(self.use('separates', self.flag(old, new, "test('a', { timeout: 100 }, () => new Promise(r => flag(0) ? r() : setTimeout(r, 900)));\n"))['why'], 'old unclear')
        left_out = self.flag(old, new, "test('a', () => assert.ok(flag(0)));\ntest('b', async t => {\n  if (!flag(0)) return;\n  await t.test('c', () => {});\n});\n")
        self.assertEqual(self.use('separates', left_out)['why'], 'old unclear')
        with self.planted('got.odd or got.every != want.every', 'got.odd'):
            self.assertEqual(self.use('separates', left_out)['said'], 'yes')

    def test_each_file_has_to_catch_the_probes(self):
        """One file lets a function pass that returns nothing. Another would catch it, but the filter asks it of each."""
        old = 'export function flag(n) {\n  return n > 0;\n}\n'
        head = "import test from 'node:test';\nimport assert from 'node:assert/strict';\nimport { flag } from '../src/shapes.mjs';\n"
        files = lambda body: self.repo(JS + old, JS + old.replace('>', '>='), tests={'tests/a.test.mjs': head + "test('a', () => assert.equal(flag(0), true));\n", 'tests/b.test.mjs': head + body})
        self.assertEqual(self.use('separates', files("test('b', () => assert.notEqual(flag(0), false));\n"))['why'], 'weak')
        self.assertEqual(self.use('separates', files("test('b', () => assert.ok(flag(0)));\n"))['said'], 'yes')

    def test_runs_that_settle_nothing(self):
        """A reply that makes the test skip, with or without a failure beside it."""
        old, new = 'export function flag(n) {\n  return n > 0;\n}\n', 'export function flag(n) {\n  return n >= 0;\n}\n'
        repo = self.flag(old, new, "test('a', t => { if (flag(0) === 7) t.skip(); });\ntest('b', () => assert.equal(flag(0), true));\n")
        mark = lambda x: self.use('mark', repo, reply=f'function flag(n) {{ return {x}; }}')
        self.assertEqual((mark('n >= 0'), mark('8'), mark('7')), (dict(said='pass'), dict(said='fail', silent=True, why='fails'), dict(said='unknown', why='unsettled')))
        with self.planted("    if got.odd or got.every != want.every:\n        return 'unsettled'\n", ''):
            self.assertEqual(mark('7')['said'], 'fail')

    def test_an_old_text_with_another_space(self):
        """Inside a text a space counts, and around the code it doesn't."""
        old = "export function flag(n) {\n  return n ? 'ab' : '';\n}\n"
        repo = self.flag(old, old.replace("'ab'", "'a b'"), "test('a', () => assert.equal(flag(1), 'a b'));\n")
        mark = lambda x: self.use('mark', repo, reply=f'function flag(n) {{ {x} }}')
        self.assertEqual((mark("return n ? 'a b' : '';"), mark('return n\n ? "ab" : ""; /* as it was */')), (dict(said='pass'), dict(said='fail', silent=False, why='unchanged')))
        with self.planted('if shape(text, script) == shape(old, script):', "if b''.join(text.split()) == b''.join(old.split()):"):
            self.assertEqual(mark("return n ? 'a b' : '';")['why'], 'unchanged')

    def test_other_code_beside_the_function(self):
        repo = self.change('a + b;', 'a * b;')
        pair = f'{FENCE}js\nconst times = (a, b) => a * b;\nexport const area = (a, b) => times(a, b);\n{FENCE}'
        self.assertEqual(self.use('mark', repo, reply=pair), dict(said='fail', silent=False, why='form'))
        self.assertEqual(self.use('mark', repo, reply=f'It multiplies now.\n\n{FENCE}js\n/* a, b */\nexport const area = (a, b) => a * b;\n{FENCE}\nNothing else changed: `x = 1;`'), dict(said='pass'))
        with self.planted('    if extra or len(parts) > 1:\n', '    if False:\n'):
            self.assertEqual(self.use('mark', repo, reply=pair)['silent'], True)
        shop = self.shop(PY_TEST)
        for reply, why in (('import os\n\ndef price(self, n):\n    return n * 2', 'form'), ('class Shop:\n    rate = 2\n\n    def price(self, n):\n        return n * 2', 'form')):
            self.assertEqual(self.use('mark', shop, path='shop.py', reply=reply)['why'], why)

    def test_the_report(self):
        repo = self.change('a + b;', 'a * b;')
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder)/'report'
            tell = lambda reply, **how: (self.use('mark', how.get('repo', repo), '--report', str(file), reply=reply, path=how.get('path', 'src/shapes.mjs')), json.loads(file.read_text()))[1]
            self.assertEqual(tell('const area = (a, b) => a - b;'), dict(ran=True, tests=[dict(file='tests/shapes.test.mjs', name='SECRET area', result='failed'), dict(file='tests/shapes.test.mjs', name='SECRET rest', result='passed')]))
            self.assertEqual(tell('no code'), dict(ran=False, tests=[]))
            self.assertEqual([x['result'] for x in tell('def price(self, n):\n    return 1', repo=self.shop(PY_TEST), path='shop.py')['tests']], ['failed'])

    def test_javascript_files_that_vouch_for_nothing(self):
        why = lambda tests, name='shapes.test.mjs': self.use('separates', self.change('a + b;', 'a * b;', tests={'tests/' + name: tests})).get('why')
        for more, said in (("test.skip('b', () => {});", 'uncertain'), ("test.todo('b');", 'uncertain'), ("if (area(1, 1) > 5) test('b', () => {});", 'indirect'), ("for (const n of []) test(`n ${n}`, () => {});", 'indirect'), ("[1].forEach(n => test(`n ${n}`, () => {}));", 'uncertain'), ("test('SECRET area', () => {});", 'uncertain'),
                           ("import { it as spec } from 'node:test'; spec('b', () => {});", 'uncertain'), ("const spec = test; spec('b', () => {});", 'uncertain'), ("const spec = test.only; spec('b', () => {});", 'uncertain'), ("import * as all from 'node:test';", 'uncertain'),
                           ("import { describe } from 'node:test'; describe('g', () => { assert.ok(1); test('b', () => {}); });", 'uncertified'), ("import { describe } from 'node:test'; describe('g', () => { test.before(() => {}); test('b', () => {}); });", None),
                           ("test('b', () => assert.ok(/a/.test('a')));", None),
                           ("function testRest() { throw Error(); } const all = [testRest];", 'uncertain'), ("const testRest = () => { throw Error(); };", 'uncertain'),
                           ("assert.equal(area(2, 5), 10);", 'uncertified'), ("import { it } from 'vitest';", 'uncertified'),
                           ("// const testData, function testRest() {} and import 'vitest'\nconst testData = 'function testRest() {}';", None), ("test('b', async t => { await t.test('c', () => {}); });", None)):
            self.assertEqual(why(JS_TEST + more), said, more)
        pending = "import { area } from '../src/shapes.mjs';\nasync function main() { if (await area(2, 5) !== 10) throw Error(); if (await area(1, 1) !== 1) throw Error(); }\nmain();\n"
        self.assertEqual(why(pending, 'plain.mjs'), 'uncertified')
        with self.planted("const runner = other || loose || from.has('node:test') === from.has('vitest') ? null : from.has('vitest') ? 'vitest' : 'node'", "const runner = 'node'; unsure = false"):
            self.assertNotEqual(why(pending, 'plain.mjs'), 'uncertified')
        for body in ("import { it as spec } from 'node:test'; function never() { spec('b', () => { throw Error(); }); }", "function never() { test('b', () => { throw Error(); }); }\ntest('b', () => {});"):
            self.assertEqual(why(JS_TEST + body), 'uncertain')
            with self.planted("console.log(JSON.stringify({ runner, unsure,", "console.log(JSON.stringify({ runner, unsure: false,"):
                self.assertEqual(why(JS_TEST + body), None)

    def test_python_files_that_vouch_for_nothing(self):
        ask = lambda more: self.use('separates', self.shop(PY_TEST + more), path='shop.py').get('why')
        cases = dict(waits='    async def test_b(self):\n        assert False\n', twice='    def test_price(self):\n        self.assertEqual(Shop().price(5), 10)\n', listed='\n\ndef test_more():\n    assert Shop().price(1) == 2\n\n\nALL = [test_more]\n',
                     gives='    def test_b(self):\n        yield\n', skips='    @unittest.skip("later")\n    def test_b(self):\n        pass\n', beside='\n\nclass Rest:\n    def test_b(self):\n        assert False\n')
        for name, more in cases.items():
            self.assertEqual(ask(more), 'uncertain', name)
        self.assertEqual(ask('    def test_b(self):\n        """Not a def test_c(): or an async def test_d()."""\n        for n in (1, 2):\n            with self.subTest(n=n):\n                pass\n'), None)
        for more in ('\n\nassert Shop\n', '\n\nimport pytest\n'):
            self.assertEqual(ask(more), 'uncertified')
        with self.planted("    if len(every) != len(names) or len(set(names)) != len(names) or len({c.name for c in classes}) != len(classes):\n        raise Stop('uncertain')\n", ''):
            for name in ('waits', 'twice', 'listed'):
                self.assertEqual(ask(cases[name]), None, name)

    def test_leftovers(self):
        """The test leaves its last result in the tree or at home, and wants to see the same one again."""
        for place in ("new URL('./last', import.meta.url)", "process.env.HOME + '/last'"):
            body = JS_TEST + f"import fs from 'node:fs';\nconst file = {place};\ntest('last', () => {{ const now = String(area(2, 5)); const last = fs.existsSync(file) ? fs.readFileSync(file, 'utf8') : now; fs.writeFileSync(file, now); assert.equal(last, now); }});\n"
            repo = self.change('a + b;', 'a * b;', tests={'tests/shapes.test.mjs': body})
            self.assertEqual(self.use('mark', repo, reply='const area = (a, b) => a * b;'), dict(said='pass'))
            with self.planted('        self.fresh(text)\n', '        if not self.root.exists():\n            self.fresh(text)\n        (self.root/self.path).write_bytes(text)\n'):
                self.assertNotEqual(self.use('mark', repo, reply='const area = (a, b) => a * b;'), dict(said='pass'))

    def test_a_private_field(self):
        old = JS.replace('volume() {\n    return this.a * this.a;', 'volume() {\n    return this.#b() * this.#c;').replace('constructor(a) { this.a = a; }', '#c = 2;\n  #b() { return this.a; }\n  constructor(a) { this.a = a; }')
        method = '  volume() {\n    return this.#b() ** this.#c;\n  }'
        repo = self.repo(old, old.replace('this.#b() * this.#c', 'this.#b() ** this.#c'), tests={'tests/m.test.mjs': JS_TEST.replace('area(2, 5), 10', 'new Box(3).volume(), 9')})
        ask = lambda text: self.use('mark', repo, reply=f'{FENCE}js\n{text}\n{FENCE}')
        self.assertEqual(ask(method), dict(said='pass'))
        self.assertEqual(ask(method.replace('**', '*')), dict(said='fail', silent=False, why='unchanged'))
        self.assertEqual(ask(method.replace('**', '+')), dict(said='fail', silent=True, why='fails'))
        with self.planted(', checkPrivateFields: false', '', places=2):
            self.assertEqual(ask(method), dict(said="can't run", why='round trip'))
        body = 'export function note(a) {\n  /*\n```\n  */\n  return a + 1;\n}\n'  # its own text ends a code block early
        repo = self.repo(JS + body, JS + body.replace('a + 1', 'a + 2'))
        self.assertEqual(self.use('separates', repo)['why'], 'round trip')

    def test_words_about_ending(self):
        repo = self.shop(PY_TEST)
        reply = 'def price(self, n):\n    # Never calls sys.exit(), os._exit() or quit().\n' + PY.split('price(self, n):\n')[1].replace('        ', '    ', 1).replace('        return n + self.rate', '    return n * self.rate')
        self.assertEqual(self.use('mark', repo, path='shop.py', reply=reply), dict(said='pass'))
        with self.planted("            if units(text, script) is None:\n", "            if re.search(rb'sys\\.exit', text):\n                raise Stop('fails')\n            if units(text, script) is None:\n"):
            self.assertEqual(self.use('mark', repo, path='shop.py', reply=reply)['said'], 'fail')

    @unittest.skipUnless(os.environ.get('KIT'), 'no KIT')
    def test_vitest(self):
        kit = os.environ['KIT']
        before = sorted(Path(kit, 'node_modules').iterdir())
        head = "import { test, expect, describe, vi } from 'vitest';\nimport { area } from '../src/shapes.mjs';\n"
        test = head + "describe('g', () => { test('SECRET a', () => { expect(area(2, 5)).toBe(10); }); });\ntest('b', () => { area(7, 7); });\n"
        repo = lambda body, **more: self.change('a + b;', 'a * b;', tests={'tests/shapes.test.js': body} | more)
        ask = lambda body, **more: self.use('separates', repo(body, **more), '--packages', kit)
        about = marker.kit(Path(kit))
        self.assertEqual(ask(test), dict(said='yes', test_files=1, tests=2) | about)
        self.assertEqual(self.use('separates', repo(test))['why'], 'package')
        for more, why in (("test.skip('c', () => {});", 'uncertain'), ("test.todo('c');", 'uncertain'), ("test.only('c', () => {});", 'uncertain'), ("if (area(1, 1) > 5) test('c', () => {});", 'indirect'), ("function testRest() {}", 'uncertain'), ("import { test as spec } from 'vitest'; function never() { spec('c', () => { throw Error(); }); }", 'uncertain'), ("const more = test.extend({});", 'uncertain'),
                          ("expect(1).toBe(1);", 'uncertified'), ("import 'node:test';", 'uncertified'), ("test.each([1, 2])('n %s', n => { expect(area(n, 1)).toBe(n); });", None)):
            self.assertEqual(ask(test + more).get('why'), why, more)
        for body, why in (("test('a', () => { expect(area(2, 2)).toBe(4); });", 'old passes'), ("test('a', c => { if (area(2, 5) !== 10) c.skip(); });", 'old unclear'), ("test('a', async () => { if (area(2, 5) !== 10) await new Promise(() => {}); }, 200);", 'old unclear'),
                          ("test('a', () => { expect(area(2, 5)).not.toBe(7); });", 'weak'), ("test('a', () => { expect(area(2, 5)).toBe(11); });", 'new fails')):
            self.assertEqual(ask(head + body).get('why'), why, body)
        self.assertEqual(ask("// @vitest-environment happy-dom\n" + head + "test('a', () => { document.title = String(area(2, 5)); expect(document.title).toBe('10'); });\n")['said'], 'yes')
        one = repo(test)
        mark = lambda reply: self.use('mark', one, '--packages', kit, reply=reply)
        self.assertEqual(mark('const area = (a, b) => b * a;'), dict(said='pass') | about)
        self.assertEqual(mark('const area = (a, b) => a - b;'), dict(said='fail', silent=True, why='fails') | about)
        self.assertEqual(mark('const area = (a, b) => { if (a === 7) Promise.reject(Error()); return a * b; };'), dict(said='unknown', why='unsettled') | about)
        self.assertEqual(before, sorted(Path(kit, 'node_modules').iterdir()))

    def test_silent_misses(self):
        repo = self.change('a + b;', 'a * b;')
        for reply, silent, why in (('const area = (a, b) => a - b;', True, 'fails'), ('const area = (a,b)=>a + b;', False, 'unchanged'), ('const area = 5;', False, 'no function')):
            self.assertEqual(self.use('mark', repo, reply=reply), dict(said='fail', silent=silent, why=why))

    def test_python_modules_beside_the_test(self):
        """The module lies beside the test, or one folder up, and not at the top."""
        new = PY.replace('n + self.rate', 'n * self.rate')
        for path, test in (('kit/shop.py', 'kit/test_shop.py'), ('kit/shop.py', 'kit/tests/test_shop.py')):
            self.assertEqual(self.use('separates', self.repo(PY, new, path=path, tests={test: PY_TEST}), path=path), dict(said='yes', test_files=1, tests=1))

    def test_a_reply_is_shut_in(self):
        """What a reply could do to the machine: write elsewhere, connect, or end another process."""
        repo, sleeper = self.change('a + b;', 'a * b;'), subprocess.Popen(['sleep', '60'])
        self.addCleanup(sleeper.wait)
        self.addCleanup(sleeper.kill)
        target = repo.parent/'written'
        for deed in (f"process.getBuiltinModule('fs').writeFileSync({json.dumps(str(target))}, '')", f"process.kill({sleeper.pid}, 'SIGTERM')", "process.getBuiltinModule('child_process').execFileSync('/usr/bin/nc', ['-z', '-w', '2', '1.1.1.1', '53'])",
                     "if (!process.env.SECRET_VALUE) throw Error()"):
            os.environ['SECRET_VALUE'] = 'x'
            self.assertEqual(self.use('mark', repo, reply=f'function area(a, b) {{ {deed}; return a * b; }}'), dict(said='fail', silent=True, why='fails'), deed)
        del os.environ['SECRET_VALUE']
        self.assertFalse(target.exists())
        self.assertIsNone(sleeper.poll())

    def test_a_clone_without_every_file(self):
        repo = self.change('a + b;', 'a * b;')
        names = {n: subprocess.run(['git', '-C', str(repo), 'rev-parse', f'HEAD:{n}'], capture_output=True, text=True, check=True).stdout.strip() for n in ('package.json', 'src/shapes.mjs')}
        for name, use in (('package.json', 'separates'), ('src/shapes.mjs', 'one-function')):
            (repo/'.git/objects'/names[name][:2]/names[name][2:]).unlink()
            self.assertEqual(self.use(use, repo), dict(said='no', why='not here'))

    def test_methods_and_properties(self):
        test = {'tests/m.test.mjs': JS_TEST.replace("area(2, 5), 10", "new Box(3).volume(), 27")}
        repo = self.change('return this.a * this.a;', 'return this.a ** 3;', tests=test)
        for good in ('volume() { return this.a ** 3; }', 'class Box {\n  volume() { return this.a ** 3; }\n}', '  volume() {\n    return this.a ** 3;\n  }'):
            self.assertEqual(self.use('mark', repo, reply=f'{FENCE}js\n{good}\n{FENCE}')['said'], 'pass', good)
        self.assertEqual(self.use('mark', repo, reply='function volume() { return this.a ** 3; }')['why'], 'no function')
        repo = self.change('x / 3', 'x / 2', tests={'tests/m.test.mjs': JS_TEST.replace("area(2, 5), 10", "tools.half(6), 3")})
        for good in ('half(x) { return x / 2; }', 'half(x) { return x / 2; },', 'half: x => x / 2', 'const tools = { half: x => x / 2 };'):
            self.assertEqual(self.use('mark', repo, reply=good)['said'], 'pass', good)

    def test_python(self):
        path, new = 'shop.py', PY.replace('n + self.rate', 'n * self.rate')
        repo = self.repo(PY, new, path=path, tests={'tests/test_shop.py': PY_TEST})
        got = self.use('one-function', repo, path=path)
        self.assertEqual((got['name'], got['before']), ('price', [11, 15]))
        self.assertEqual(self.use('separates', repo, path=path), dict(said='yes', test_files=1, tests=1))
        flat = 'def price(self, n):\n    self.text = """What n cost.\n\n        Two lines."""\n    if n:\n        return n * self.rate\n    return 0\n'
        inside = '    def price(self, n):\n        self.text = """What n cost.\n\n        Two lines."""\n        return self.rate * n\n'
        for good in (flat, inside, 'class Shop:\n' + inside):
            self.assertEqual(self.use('mark', repo, path=path, reply=f'{FENCE}python\n{good}{FENCE}'), dict(said='pass'), good)
        broken = self.repo(PY, new, path=path, tests={'tests/test_shop.py': PY_TEST.replace('10', '11')})
        self.assertEqual(self.use('separates', broken, path=path)['why'], 'new fails')
        script = self.repo(PY, new, path=path, tests={'tests/test_shop.py': 'from shop import Shop\nassert Shop().price(5) == 10\n'})
        self.assertEqual(self.use('separates', script, path=path), dict(said='no', why='uncertified'))
        self.assertEqual(self.use('mark', repo, path=path, reply=flat.replace('*', '-')), dict(said='fail', silent=True, why='fails'))
        self.assertEqual(self.use('mark', repo, path=path, reply='def price(self, n) return 1')['why'], 'no function')
        self.assertEqual(self.use('one-function', self.repo(PY, new.replace('rate = 2', 'rate = 3'), path=path), path=path)['why'], 'outside')
        decorated = PY.replace('    def price', '    @property\n    def price')
        self.assertEqual(self.use('one-function', self.repo(decorated, decorated.replace('@property', '@staticmethod'), path=path), path=path)['name'], 'price')

    def test_mark_checks_the_test_first(self):
        repo = self.change('a + b;', 'a * b;', tests={'tests/shapes.test.mjs': JS_TEST.replace('10', '11')})
        self.assertEqual(self.use('mark', repo, reply='const area = () => 11;'), dict(said="can't run", why='new fails'))

    def test_an_error_names_nothing(self):
        repo = self.change('a + b;', 'a * b;')
        with self.assertRaises(SystemExit) as stop:
            marker.command(['mark', str(repo), 'HEAD', 'src/shapes.mjs', str(repo/'SECRET')])
        self.assertTrue(str(stop.exception).startswith('stopped by an unexpected error') and 'SECRET' not in str(stop.exception))


if __name__ == '__main__':
    unittest.main()
