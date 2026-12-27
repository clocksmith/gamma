"""marker.py on made-up repositories. No item is opened. Needs git, Node and macOS's sandbox. usage: python3 test_marker.py"""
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
        self.assertEqual(why({'tests/plain.mjs': plain}), dict(said='yes', test_files=1, tests=0))
        self.assertEqual(why({'tests/plain.mjs': plain, 'tests/shapes.test.mjs': JS_TEST.replace('area(2, 5), 10', 'area(2, 2), 4')}), dict(said='yes', test_files=2, tests=2))
        run, runs = marker.Tree.run, []

        def second_fails(*how):
            runs.append(run(*how))
            return runs[-1]._replace(clean=False) if len(runs) == 2 else runs[-1]
        with mock.patch.object(marker.Tree, 'run', second_fails):
            self.assertEqual(why({'tests/shapes.test.mjs': JS_TEST})['why'], 'unsteady')

    def test_slow(self):
        before, marker.SECONDS = marker.SECONDS, 1.5
        try:
            repo = self.change('a + b;', 'a * b;', tests={'tests/slow.mjs': "await new Promise(r => setTimeout(r, 9000));\n"})
            self.assertEqual(self.use('separates', repo)['why'], 'slow')
            repo = self.change('a + b;', 'a * b;')
            begin = time.monotonic()
            self.assertEqual(self.use('mark', repo, reply='const area = (a, b) => { for (;;); };'), dict(said='fail', why='reply slow'))
            self.assertLess(time.monotonic() - begin, 15)
        finally:
            marker.SECONDS = before

    def test_packages(self):
        repo = self.change('a + b;', 'a * b;', tests={'tests/shapes.test.mjs': "import 'made-up';\n" + JS_TEST, '.gitignore': 'node_modules\n'})
        (repo/'node_modules/made-up').mkdir(parents=True)
        (repo/'node_modules/made-up/package.json').write_text('{"name": "made-up", "type": "module", "exports": "./i.js"}')
        (repo/'node_modules/made-up/i.js').write_text("import fs from 'node:fs'; let wrote = true; try { fs.writeFileSync(new URL('./x', import.meta.url), ''); } catch { wrote = false; } if (wrote) throw Error();")
        self.assertEqual(self.use('separates', repo)['why'], 'package')
        self.assertEqual(self.use('separates', repo, '--packages')['said'], 'yes')

    def test_marks(self):
        repo = self.change('a + b;', 'a * b;')
        mark = lambda reply: self.use('mark', repo, reply=reply)
        for good in ('```js\nconst area = (a, b) => b * a;\n```', 'Here:\n\n```js\nexport const area = (a, b) => {\n  return a * b;\n};\n```\nDone.', 'function area(a, b) { return a * b; }',
                     '~~~\nexport function area(a, b) { return a * b; }\n~~~', '```js\nconst area = (a, b) => a * b;', '```sh\nnode x\n```\n```js\nconst area = (a, b) => a * b\n```',
                     '```js\nfunction area(a, b) { const area = () => a * b; return area(); }\n```'):
            self.assertEqual(mark(good), dict(said='pass'), good)
        for bad, why in (('```js\nconst area = (a, b) => a - b;\n```', 'fails'), ('```js\nconst surface = (a, b) => a * b;\n```', 'no function'), ('```js\nconst area = (a, b) => a * ;\n```', 'no function'), ('', 'no function'),
                         ('function area(a, b) { with ({}) { return a * b; } }', 'broken'),
                         ('```js\nconst area = (a, b) => a * b;\n```\n```js\nconst area = (a, b) => b * a;\n```', 'several'), ('```js\nconst area = (a, b) => multiply(a, b);\nconst multiply = (a, b) => a * b;\n```', 'fails'),
                         ('```js\nconst area = (a, b) => process.exit(0);\n```', 'unfinished')):
            self.assertEqual(mark(bad), dict(said='fail', why=why), bad)

    def test_an_early_end_is_no_pass(self):
        repo = self.change('a + b;', 'a * b;', tests={'tests/plain.mjs': "import { area } from '../src/shapes.mjs';\nif (area(2, 5) !== 10) throw Error();\n"})
        self.assertEqual(self.use('mark', repo, reply='const area = (a, b) => process.exit(0);'), dict(said='fail', why='unfinished'))
        repo = self.repo(PY, PY.replace('n + self.rate', 'n * self.rate'), path='shop.py', tests={'tests/test_shop.py': 'from shop import Shop\nassert Shop().price(5) == 10\n'})
        self.assertEqual(self.use('mark', repo, path='shop.py', reply='def price(self, n):\n    raise SystemExit'), dict(said='fail', why='unfinished'))
        self.assertEqual(self.use('mark', repo, path='shop.py', reply='def price(self, n):\n    return n * 2'), dict(said='pass'))

    def test_uncertain_tests_are_refused(self):
        why = lambda tests: self.use('separates', self.change('a + b;', 'a * b;', tests=tests))
        head = "import { area } from '../src/shapes.mjs';\n"
        for body, said in (("test.skip('b', () => {});", 'uncertain'), ("test.todo('b');", 'uncertain'), ("function testRest() { throw Error(); }", 'uncertain'), ("function testRest() {} testRest();", None)):
            self.assertEqual(why({'tests/shapes.test.mjs': JS_TEST + body}).get('why'), said, body)
        check = 'if (await area(2, 5) !== 10) { console.log("no"); process.exit(1); }'
        for body, said in ((f'async function main() {{ {check} }}\nmain();', 'weak'), (f'async function main() {{ {check} console.log("2 passed"); }}\nmain();', None), (f'{check} process.exit(0);', 'uncertain'),
                           (f'{check} console.log("2 passed"); process.exit(0);', None), (f'{check} console.log(Math.random()); process.exit(0);', 'uncertain'), ('area(2, 5); if (area.toString().includes("+")) throw Error();', 'weak')):
            self.assertEqual(why({'tests/plain.mjs': head + body}).get('why'), said, body)
        repo = self.change('a + b;', 'a * b;', tests={'tests/plain.mjs': head + f'{check} console.log("2 passed"); process.exit(0);'})
        self.assertEqual(self.use('mark', repo, reply='const area = (a, b) => b * a;'), dict(said='pass'))
        self.assertEqual(self.use('mark', repo, reply='const area = (a, b) => process.exit(0);'), dict(said="can't run", why='unclear'))
        repo = self.change('a + b;', 'a * b;', tests={'tests/shapes.test.mjs': JS_TEST.replace('assert.equal(around', 'area(7, 7); assert.equal(around')})
        self.assertEqual(self.use('mark', repo, reply='const area = (a, b) => a === 7 ? process.exit(0) : a * b;'), dict(said='fail', why='unfinished'))  # only the last test meets it
        for more in ('    @unittest.skip("later")\n    def test_b(self):\n        pass\n', '\n\nclass Rest:\n    def test_b(self):\n        assert False\n'):
            self.assertEqual(self.use('separates', self.shop(PY_TEST + more), path='shop.py')['why'], 'uncertain')

    def shop(self, test):
        return self.repo(PY, PY.replace('n + self.rate', 'n * self.rate'), path='shop.py', tests={'tests/test_shop.py': test})

    def planted(self, *change):
        """The marker with a fault planted in it."""
        text = Path(marker.__file__).read_text()
        self.assertEqual(text.count(change[0]), 1, change[0])
        faulty = types.ModuleType('faulty')
        exec(compile(text.replace(*change), 'faulty', 'exec'), faulty.__dict__)
        return mock.patch.object(marker, 'command', faulty.command)

    def test_a_test_beside_the_class(self):
        """unittest runs the class and not the function beside it, which would have failed a constant."""
        repo = self.shop(PY_TEST + '\n\ndef test_more():\n    assert Shop().price(1) == 2\n')
        ask = lambda: self.use('separates', repo, path='shop.py')
        self.assertEqual(ask(), dict(said='no', why='uncertain'))
        with self.planted(' and intended((self.clean/test).read_bytes()) <= set(seen)', ''):
            self.assertEqual(ask()['said'], 'yes')

    def test_leftovers(self):
        """The test leaves its last result in the tree or at home, and wants to see the same one again."""
        for place in ("new URL('./last', import.meta.url)", "process.env.HOME + '/last'"):
            body = f"import fs from 'node:fs';\nimport {{ area }} from '../src/shapes.mjs';\nconst file = {place}, now = String(area(2, 5));\nif (fs.existsSync(file) && fs.readFileSync(file, 'utf8') !== now) throw Error('SECRET');\nfs.writeFileSync(file, now);\nif (now !== '10') throw Error();\n"
            repo = self.change('a + b;', 'a * b;', tests={'tests/plain.mjs': body})
            self.assertEqual(self.use('mark', repo, reply='const area = (a, b) => a * b;'), dict(said='pass'))
            with self.planted('        self.fresh(text)\n', '        if not self.root.exists():\n            self.fresh(text)\n        (self.root/self.path).write_bytes(text)\n'):
                self.assertNotEqual(self.use('mark', repo, reply='const area = (a, b) => a * b;'), dict(said='pass'))

    def test_a_private_field(self):
        old = JS.replace('volume() {\n    return this.a * this.a;', 'volume() {\n    return this.#b() * this.#c;').replace('constructor(a) { this.a = a; }', '#c = 2;\n  #b() { return this.a; }\n  constructor(a) { this.a = a; }')
        method = '  volume() {\n    return this.#b() ** this.#c;\n  }'
        repo = self.repo(old, old.replace('this.#b() * this.#c', 'this.#b() ** this.#c'), tests={'tests/m.test.mjs': JS_TEST.replace('area(2, 5), 10', 'new Box(3).volume(), 9')})
        ask = lambda text: self.use('mark', repo, reply=f'{FENCE}js\n{text}\n{FENCE}')
        self.assertEqual(ask(method), dict(said='pass'))
        self.assertEqual(ask(method.replace('**', '*')), dict(said='fail', why='fails'))
        with self.planted(', checkPrivateFields: false', ''):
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

    def test_a_reply_is_shut_in(self):
        """What a reply could do to the machine: write elsewhere, connect, or end another process."""
        repo, sleeper = self.change('a + b;', 'a * b;'), subprocess.Popen(['sleep', '60'])
        self.addCleanup(sleeper.wait)
        self.addCleanup(sleeper.kill)
        target = repo.parent/'written'
        for deed in (f"process.getBuiltinModule('fs').writeFileSync({json.dumps(str(target))}, '')", f"process.kill({sleeper.pid}, 'SIGTERM')", "process.getBuiltinModule('child_process').execFileSync('/usr/bin/nc', ['-z', '-w', '2', '1.1.1.1', '53'])",
                     "if (!process.env.SECRET_VALUE) throw Error()"):
            os.environ['SECRET_VALUE'] = 'x'
            self.assertEqual(self.use('mark', repo, reply=f'function area(a, b) {{ {deed}; return a * b; }}'), dict(said='fail', why='fails'), deed)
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
        self.assertEqual(self.use('separates', script, path=path), dict(said='yes', test_files=1, tests=0))
        self.assertEqual(self.use('mark', repo, path=path, reply=flat.replace('*', '-')), dict(said='fail', why='fails'))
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
