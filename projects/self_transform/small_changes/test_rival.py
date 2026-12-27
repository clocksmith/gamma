"""rival.py on made-up items, replies and one made-up repository. usage: python3 test_rival.py"""
import contextlib
import io
import itertools
import json
from pathlib import Path
import random
import re
import subprocess
import tempfile
import types
import unittest

import marker
import rival
import template

F = '`'*3
OLD = "// a shop\nexport const rate = 2;\nexport function price(n) {\n  return n + rate; // SECRET\n}\n"
TEST = "import test from 'node:test';\nimport assert from 'node:assert/strict';\nimport { price } from '../src/shop.mjs';\ntest('SECRET', () => assert.equal(price(5), 10));\n"
SHOP = "class Shop:\n    rate = 2\n\n    def price(self, n):\n        return n + self.rate\n"
ITEM = dict(id='item-1', language='js', name='price', file=OLD, message='price: multiply')
KINDS = 'right', 'silent', 'open', 'unknown'


def quiet(run, *args):
    shown = io.StringIO()
    with contextlib.redirect_stdout(shown):
        return run(*args), shown.getvalue()


def planted(old, new):
    text = Path(rival.__file__).read_text()
    assert text.count(old) == 1, (text.count(old), old)
    faulty = types.ModuleType('faulty')
    faulty.__file__ = rival.__file__
    exec(compile(text.replace(old, new), 'faulty', 'exec'), faulty.__dict__)
    return faulty


def repository(folder, path, old, new, tests):
    git = lambda *words: subprocess.run(['git', '-C', str(folder), '-c', 'user.name=x', '-c', 'user.email=x@x', *words], check=True, capture_output=True)
    folder.mkdir()
    git('init', '-q')
    for text, more in ((old, {}), (new, tests)):
        for name, body in {path: text, **more}.items():
            (folder/name).parent.mkdir(parents=True, exist_ok=True)
            (folder/name).write_text(body)
        git('add', '-A')
        git('commit', '-qm', 'x')
    return folder


class Asks(unittest.TestCase):
    def test_the_words(self):
        first, second = rival.words(ITEM), rival.words(ITEM, True)
        self.assertEqual(first, template.ask(ITEM) + ' The function `price` has to change, and your reply is checked against the old version.')
        self.assertEqual(second, first + ' You were asked this before, and `price` came back unchanged.')
        page = Path(rival.__file__).with_name('RIVAL.md').read_text()
        for sentence in (rival.MUST, rival.AGAIN):
            self.assertIn('> ' + sentence.strip().format(name='NAME'), page)

    def test_the_files(self):
        with tempfile.TemporaryDirectory() as folder:
            items, out, answers, takes = (Path(folder)/x for x in ('items', 'out', 'answers', 'takes'))
            rows = [ITEM | dict(id=f'item-{n}') for n in range(10)]
            items.write_text(''.join(json.dumps(r) + '\n' for r in rows))
            self.assertEqual(quiet(rival.command, ['ask', str(items), str(out)])[1], '10 requests\n')
            made = [json.loads(x) for x in out.read_text().splitlines()]
            self.assertTrue(all(set(r) == {'id', 'spec', 'code', 'shown'} and len(r['shown']) == 3 and r['spec'] == rival.words(ITEM) for r in made))
            said = ['old', 'changed', 'none', 'old'] + ['changed']*6
            answers.write_text(''.join(json.dumps(dict(id=f'item-{n}', answer='SECRET', ended=n != 3, think=dict(started=False, closed=False))) + '\n' for n in range(10)))
            takes.write_text(json.dumps({f'item-{n}': dict(said=x, other=False) for n, x in enumerate(said)}))
            out.unlink()
            again = lambda module: quiet(module.command, ['again', str(items), str(answers), str(takes), str(out)])[1]
            self.assertEqual(again(rival), '1 requests\n')  # item-3 was cut, so nobody knows what it would have been
            self.assertEqual([(r['id'], r['spec']) for r in map(json.loads, out.read_text().splitlines())], [('item-0', rival.words(ITEM, True))])
            self.assertEqual(again(planted("if whole(rows[k]) and took[k]", 'if took[k]')), '2 requests\n')
            items.write_text(''.join(json.dumps(r) + '\n' for r in rows[:9]))
            with self.assertRaises(SystemExit):
                rival.command(['ask', str(items), str(out)])


class Takes(unittest.TestCase):
    def test_javascript(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            repo = repository(folder/'r', 'src/shop.mjs', OLD, OLD.replace('n + rate', 'n * rate'), {'tests/shop.test.mjs': TEST})
            reply, taken = folder/'reply', folder/'taken'

            def take(text, module=rival):
                reply.write_text(text)
                taken.unlink(missing_ok=True)
                _, shown = quiet(module.command, ['take', str(repo), 'HEAD', 'src/shop.mjs', str(reply), str(taken)])
                self.assertNotIn('SECRET', shown)
                got = json.loads(shown)
                return got['said'], got['other']
            good, old = 'export function price(n) {\n  return n * rate;\n}', 'function price(n) {\n  return n + rate;\n}'
            block = lambda x: f'{F}js\n{x}\n{F}'
            for text, want in ((block(good), ('changed', False)), (block(old), ('old', False)), (block('// new\nfunction price(n) { return n + rate }'), ('old', False)), (block('import x from "y";\nconst rate = 2;\n' + good), ('changed', True)),
                               (block('const spare = 1;\n' + old), ('old', True)), (block(good) + '\nRun it:\n' + block('node x'), ('changed', True)), (block(good) + '\n' + block(old), ('none', True)), ('Nothing has to change.', ('none', False)),
                               (block('function cost(n) {\n  return n;\n}'), ('none', False)), (block('function price(n) {'), ('none', False)), (f'It multiplies.\n{block(good)}\nDone.', ('changed', False)), (good, ('changed', False)),
                               (block('function price(n) {\n  return "' + F + '";\n}'), ('changed', False)), (block("function price(n) {\n  return 'n + rate';\n}"), ('changed', False))):
                self.assertEqual(take(text), want, text)
                self.assertEqual(taken.exists(), want[0] != 'none')
            # the marker calls the whole reply a miss of form, and passes the function alone
            mark = lambda path: json.loads(quiet(marker.command, ['mark', str(repo), 'HEAD', 'src/shop.mjs', str(path)])[1])
            take(block('const spare = 1;\n' + good))
            self.assertEqual((mark(reply)['why'], mark(taken)), (marker.REASONS['form'], dict(said='pass')))
            take(block('const spare = 1;\n' + old))
            self.assertEqual(mark(taken)['why'], marker.REASONS['unchanged'])
            self.assertEqual(take(block(old), planted("'old' if same else", "'changed' if same else"))[0], 'changed')
            self.assertEqual(take(block(good) + '\n' + block(old), planted('if len(found) != 1:', 'if not found:'))[0], 'changed')

    def test_python(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            repo = repository(folder/'r', 'shop.py', SHOP, SHOP.replace('n + self', 'n * self'), {'tests/test_shop.py': 'import unittest\n'})
            for text, want in (('def price(self, n):\n    return n + self.rate', 'old'), ('    def price(self, n):  # as it was\n        return n + self.rate', 'old'), ('import os\n\nclass Shop:\n    def price(self, n):\n        return n * self.rate', 'changed'), ('def cost(self):\n    pass', 'none')):
                (folder/'reply').write_text(f'{F}python\n{text}\n{F}')
                got = json.loads(quiet(rival.command, ['take', str(repo), 'HEAD', 'shop.py', str(folder/'reply'), str(folder/'taken')])[1])
                self.assertEqual(got['said'], want, text)


def by_hand(right, silent, unknown, minutes):
    """Try every unknown reply on both sides as right and as wrong."""
    leads = {4 + sum(a) - right - sum(b) >= 2 for a in itertools.product((0, 1), repeat=4) for b in itertools.product((0, 1), repeat=unknown)}
    return 'lead' if leads == {True} else 'open' if True in leads or minutes >= 104 else 'level' if silent >= 2 else 'few' if silent + unknown < 2 else 'open'


def agrees(module):
    return all(module.verdict(r, s, u, m) == by_hand(r, s, u, m) for r in range(11) for u in range(11 - r) for s in range(11 - r - u) for m in (60, 103, 104, 110))


class Rule(unittest.TestCase):
    def test_the_verdict(self):
        self.assertTrue(agrees(rival))
        self.assertEqual([rival.verdict(r, 2, 0, 90) for r in range(9)], ['lead']*3 + ['open']*4 + ['level']*2)
        self.assertEqual((rival.verdict(7, 1, 0, 90), rival.verdict(7, 2, 0, 104), rival.verdict(2, 2, 1, 90)), ('few', 'open', 'open'))
        self.assertEqual((rival.verdict(7, 1, 2, 90), rival.verdict(7, 0, 1, 90), rival.verdict(8, 0, 2, 90)), ('open', 'few', 'open'))  # unknown replies could be the silent misses
        for old, new in (('LEAD, SILENT = 10, 2, 2', 'LEAD, SILENT = 10, 1, 2'), ('LEAD, SILENT = 10, 2, 2', 'LEAD, SILENT = 10, 2, 1'), ("range(THOUGHT['unknown'] + 1)", 'range(1)'), ('for b in range(unknown + 1)', 'for b in range(1)'),
                         ("minutes < THOUGHT['minutes']", 'True'), ("minutes < THOUGHT['minutes']", "minutes <= THOUGHT['minutes']"), ('dict(right=4, unknown=4', 'dict(right=5, unknown=3'), ('silent + unknown < SILENT', 'True')):
            self.assertFalse(agrees(planted(old, new)), new)

    def test_the_thought_arm_is_the_published_one(self):
        page = Path(rival.__file__).with_name('RESULT.md').read_text()
        self.assertIn('| With a thought | 4 | 2 | 0 | 4 |', page)
        self.assertIn('| Minutes, with loading and checks | 55 | 104 |', page)

    def test_the_sums(self):
        rng, seen = random.Random(4), dict(lead=0, level=0, open=0)
        for _ in range(20000):
            got = ['unknown' if rng.random() < .1 else rng.random() < .3 for _ in range(10)]
            seen[rival.verdict(got.count(True), 2, got.count('unknown'), 0)] += 1
        for k, p in rival.rates(.3, .1).items():
            self.assertAlmostEqual(seen[k]/20000, p, delta=.012)
        self.assertEqual(quiet(rival.chance)[1], Path(rival.__file__).with_name('rival_chance.txt').read_text())

    def test_the_table_on_the_page(self):
        rows = re.findall(r'^\| (\d+)% \| (\d+)% \| (\d+)% \| (\d+)% \|$', Path(rival.__file__).with_name('RIVAL.md').read_text(), re.M)
        self.assertEqual(len(rows), 5)
        for p, *shown in rows:
            for x, y in zip(shown, rival.rates(int(p)/100).values()):
                self.assertLess(abs(int(x) - 100*y), .501, p)

    def test_the_files(self):
        marks = dict(right={'said': 'pass'}, silent={'said': 'fail', 'silent': True, 'why': 'SECRET'}, open={'said': 'fail', 'silent': False, 'why': 'SECRET'}, unknown={'said': 'unknown', 'why': 'SECRET'})
        with tempfile.TemporaryDirectory() as folder:
            names = itertools.count()

            def put(text):
                path = Path(folder)/str(next(names))
                path.write_text(text)
                return str(path)

            def run(said, minutes, ids=None, cut=(), thinks=False, other=()):
                ids = [f'item-{n}' for n in (ids or range(len(said)))]
                return [put(''.join(json.dumps(dict(id=k, spec='SECRET')) + '\n' for k in ids)),
                        put(''.join(json.dumps(dict(id=k, answer='SECRET', ended=n not in cut, think=dict(started=thinks, closed=False))) + '\n' for n, k in enumerate(ids))),
                        put(json.dumps({k: dict(said=x, other=n in other) for n, (k, x) in enumerate(zip(ids, said))})), str(minutes)]

            def judge(found, first, second=None, eye=None, leave=(), module=rival):
                m = put(json.dumps({f'item-{n}': marks[k] for n, k in enumerate(found) if n not in leave}))
                e = put(json.dumps({f'item-{n}': k for n, k in enumerate(eye or found)}))
                out, shown = quiet(module.judge, m, e, first, second)
                self.assertFalse('SECRET' in shown or 'item-' in shown)
                return out
            pick = lambda out, *keys: tuple(out[k] for k in keys)
            first = run(['old']*2 + ['changed']*8, 55, other=(5,))
            second = run(['changed', 'old'], 20.5, ids=[0, 1])
            found = ['right', 'open', 'right'] + ['silent']*6 + ['open']
            out = judge(found, first, second)
            self.assertEqual(pick(out, *KINDS, 'asked_again', 'still_old', 'other_code', 'minutes'), (2, 6, 2, 0, 2, 1, 1, 75.5))
            self.assertEqual((out['said'], len(out['questions'])), (rival.WORDS['lead'], 2))
            # a reply that is still old is an open miss, whatever its mark says, and a mark can be missing only at the price of an unknown
            self.assertEqual(pick(judge(['right']*10, first, second, eye=['right', 'open'] + ['right']*8), *KINDS, 'differ'), (9, 0, 1, 0, 0))
            self.assertEqual(pick(judge(found, first, second, leave=(2,)), *KINDS, 'differ'), (1, 6, 2, 1, 1))
            self.assertEqual(pick(judge(found, first, second, eye=['silent'] + found[1:]), *KINDS, 'differ'), (1, 6, 2, 1, 1))
            cut = run(['old', 'old'] + ['changed']*8, 55, cut=(1, 2))  # the cut old one isn't asked again
            self.assertEqual(pick(judge(found, cut, run(['changed'], 20, ids=[0])), *KINDS, 'cut', 'asked_again'), (1, 6, 1, 2, 2, 1))
            self.assertEqual(judge(['right']*8 + ['silent']*2, run(['changed']*10, 55))['said'], rival.WORDS['level'])
            for wrong in ((first, None), (run(['changed']*10, 55), second), (first, run(['changed']*2, 20, ids=[0, 2])), (first, run(['changed']*3, 20, ids=[0, 1, 2])), (first, run(['changed'], 20, ids=[0])),
                          (run(['old']*2 + ['changed']*7, 55), second), (run(['old']*2 + ['changed']*8, 55, thinks=True), second), (run(['old']*2 + ['other']*8, 55), second)):
                with self.assertRaises(SystemExit):
                    judge(found, *wrong)
            with self.assertRaisesRegex(SystemExit, 'frozen'):  # a run that broke off after nine
                judge(['right']*9, run(['changed']*9, 55))
            for k in (1, 2):  # nine answers, or nine takes, to ten questions
                short = run(['changed']*10, 55)
                short[k] = run(['changed']*9, 55)[k]
                with self.assertRaisesRegex(SystemExit, 'the ids differ from the questions'):
                    judge(['right']*10, short)
            twice = list(first)
            twice[2] = put(Path(first[2]).read_text()[:-1] + ', "item-0": {"said": "changed", "other": false}}')
            with self.assertRaisesRegex(SystemExit, 'twice'):
                judge(found, twice, second)
            for old, new in (('minutes + float(second[3])', 'minutes'), ("'open' if took[k]['said'] != 'changed' else ", ''), ('whole(r) and found == seen[k]', 'whole(r)'), ('found if whole(r) and', 'found if'), ('took | took2', 'took'), ('if set(rows2) != set(left):', 'if False:')):
                faulty, same = planted(old, new), True
                for args in ((['right']*10, first, second, ['right', 'open'] + ['right']*8), (found, first, second, ['silent'] + found[1:]), (found, cut, run(['changed'], 20, ids=[0])), (found, first, run(['changed']*2, 20, ids=[0, 2]))):
                    got = []
                    for module in (rival, faulty):
                        try:
                            got.append({k: v for k, v in judge(*args, module=module).items()})
                        except SystemExit as why:
                            got.append(str(why))
                    same = same and got[0] == got[1]
                self.assertFalse(same, new)


if __name__ == '__main__':
    unittest.main()
