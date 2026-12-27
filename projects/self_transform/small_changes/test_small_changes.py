"""template.py and rule.py on made-up items. No item of the test is opened. usage: python3 test_small_changes.py"""
import contextlib
import io
import itertools
import json
from pathlib import Path
import random
import tempfile
import types
import unittest

import rule
import template

ITEM = dict(id='item-1', language='js', name='area', file='export const area = (a, b) => a + b;\n', message='area: multiply the sides\n\nIt added them.')


def quiet(run, *args):
    shown = io.StringIO()
    with contextlib.redirect_stdout(shown):
        return run(*args), shown.getvalue()


class Requests(unittest.TestCase):
    def test_the_words(self):
        text = template.ask(ITEM)
        self.assertIn('```js\nexport const area = (a, b) => a + b;\n```\n', text)
        self.assertIn('describes:\n\n> area: multiply the sides\n>\n> It added them.\n\nChange only the function `area`.', text)
        self.assertLess(text.index('export const'), text.index('multiply'))
        self.assertNotIn('{', text)

    def test_braces_and_fences(self):
        text = template.ask(ITEM | dict(file='const area = () => { return `{name}`; };\n// ````\n'))
        self.assertIn('`````js\nconst area = () => { return `{name}`; };\n// ````\n`````\n', text)

    def test_refusals(self):
        self.assertIsNone(template.refused(ITEM))
        for bad in (dict(name='volume'), dict(message=' '), dict(file='area <|end_message|>'), dict(id='src/a.js'), dict(test='x'), dict(function='x'), dict(language='')):
            self.assertTrue(template.refused(ITEM | bad), bad)

    def test_the_file(self):
        with tempfile.TemporaryDirectory() as folder:
            items, out = Path(folder)/'items', Path(folder)/'out'
            write = lambda rows: items.write_text(''.join(json.dumps(r) + '\n' for r in rows))
            rows = [ITEM | dict(id=f'item-{n}') for n in range(12)]
            write(rows)
            _, shown = quiet(template.write, items, out)
            made = [json.loads(x) for x in out.read_text().splitlines()]
            self.assertEqual((shown, [r['id'] for r in made]), ('12 requests\n', [r['id'] for r in rows]))
            self.assertTrue(all(set(r) == {'id', 'spec', 'code', 'shown'} and len(r['shown']) == 3 for r in made))  # what the worker checks
            for bad in (rows[:11], rows[:11] + rows[:1], rows + rows[:1], rows[:11] + [ITEM | dict(name='SECRET')], rows[:11] + [ITEM | dict(id='item-11', function='SECRET')]):
                write(bad)
                with self.assertRaises(SystemExit) as stop:
                    template.write(items, out)
                self.assertNotIn('SECRET', str(stop.exception))

    def test_the_limits_fill_the_window(self):
        self.assertEqual(template.REQUEST + template.THOUGHT + template.ANSWER + 7, 8192)
        self.assertLess(template.FUNCTION, template.ANSWER)


def by_hand(known, known2):
    """The verdict from lists of replies, where every unknown one is tried as each thing that it could be."""
    ways = lambda replies, could: itertools.product(*(could if x == 'unknown' else (x,) for x in replies))
    said = {sum(x != 'right' for x in a) >= 4 and sum(x == 'right' for x in b) - sum(x == 'right' for x in a) >= 2 and sum(x == 'silent' for x in b) >= 2
            for a in ways(known, ('right', 'open')) for b in ways(known2, ('right', 'silent', 'open'))}
    return 'none' if len(said) == 2 else 'pass_' if said == {True} else 'stop'


def agrees(module):
    """Is every verdict the one found by hand? Few unknown replies, so that all of them can be tried."""
    rng = random.Random(5)
    for _ in range(1500):
        # near the lines, where a small fault shows
        right, right2 = rng.randint(5, 10), rng.randint(6, 12)
        a, b = ['right']*right + ['open']*(12 - right), ['right']*right2 + [rng.choice(('silent', 'silent', 'open')) for _ in range(12 - right2)]
        for x in (a, b):
            for k in rng.sample(range(12), rng.choice((0, 0, 1, 2))):
                x[k] = 'unknown'
        n = lambda x, k: x.count(k)
        if module.verdict(n(a, 'right'), n(a, 'unknown'), n(b, 'right'), n(b, 'silent'), n(b, 'unknown')) != by_hand(a, b) or module.needed(n(a, 'right')) != (12 - n(a, 'right') >= 4):
            return False
    return True


class Rule(unittest.TestCase):
    def test_the_verdict(self):
        self.assertTrue(agrees(rule))

    def test_the_lines(self):
        for args, said in (((8, 0, 10, 2, 0), 'pass_'), ((9, 0, 11, 1, 0), 'stop'), ((8, 0, 9, 3, 0), 'stop'), ((8, 0, 10, 1, 0), 'stop'), ((8, 0, 9, 2, 1), 'none'), ((8, 1, 11, 1, 0), 'stop'), ((7, 1, 10, 2, 0), 'pass_'), ((8, 1, 10, 2, 0), 'none'),
                           ((0, 0, 0, 12, 0), 'stop'), ((4, 0, 8, 2, 2), 'pass_')):
            self.assertEqual(rule.verdict(*args), said, args)
        self.assertEqual([rule.needed(n) for n in (0, 8, 9, 12)], [True, True, False, False])

    def test_planted_faults(self):
        text = Path(rule.__file__).read_text()
        for old, new in (('MISSES, REPAIRS, SILENT = 12, 4, 2, 2', 'MISSES, REPAIRS, SILENT = 12, 3, 2, 2'), ('MISSES, REPAIRS, SILENT = 12, 4, 2, 2', 'MISSES, REPAIRS, SILENT = 12, 4, 1, 2'), ('MISSES, REPAIRS, SILENT = 12, 4, 2, 2', 'MISSES, REPAIRS, SILENT = 12, 4, 2, 3'),
                         ('range(unknown + 1)', 'range(1)'), ('range(unknown2 + 1)', 'range(1)'), ('range(unknown2 - b + 1)', 'range(1)'), ('range(unknown2 - b + 1)', 'range(unknown2 + 1)'),
                         ("'none' if len(said) == 2 else ", ''), ('return COUNT - right >= MISSES', 'return COUNT - right > MISSES'), ('right2 + b - right - a >=', 'right2 + b - right >=')):
            self.assertEqual(text.count(old), 1, old)
            faulty = types.ModuleType('faulty')
            exec(compile(text.replace(old, new), 'faulty', 'exec'), faulty.__dict__)
            self.assertFalse(agrees(faulty), new)

    def test_the_sums(self):
        for scene in rule.SCENES.values():
            self.assertAlmostEqual(sum(scene), 1)
            self.assertAlmostEqual(sum(rule.rates(scene, .5, .1).values()), 1)
        rng, scene, seen = random.Random(3), rule.SCENES['much help'], dict.fromkeys(rule.WORDS, 0)
        for _ in range(20000):  # the same by drawing
            kinds = rng.choices(range(4), scene, k=12)
            after = ['unknown' if rng.random() < .1 else 'right' if k in (0, 3) else 'silent' if rng.random() < .7 else 'open' for k in kinds]
            right = sum(k in (1, 3) for k in kinds)
            seen[rule.verdict(right, 0, *(after.count(x) for x in ('right', 'silent', 'unknown'))) if rule.needed(right) else 'stop'] += 1
        for k, p in rule.rates(scene, .7, .1).items():
            self.assertAlmostEqual(seen[k]/20000, p, delta=.012)

    def test_the_files(self):
        marks = dict(right={'said': 'pass'}, silent={'said': 'fail', 'silent': True, 'why': 'SECRET'}, open={'said': 'fail', 'silent': False, 'why': 'SECRET'}, unknown={'said': 'unknown', 'why': 'SECRET', 'kit': 'x'})
        with tempfile.TemporaryDirectory() as folder:
            def files(name, kinds, thinks, sha='s', cut=(), eye={}):
                a, m, e = (Path(folder)/(name + x) for x in 'ame')
                a.write_text(''.join(json.dumps(dict(id=f'item-{n}', answer='SECRET', prompt_sha=f'{sha}{n}', ended=cut.get(n) != 'answer', think=dict(started=thinks, closed=thinks and cut.get(n) != 'thought'))) + '\n' for n in range(len(kinds))))
                m.write_text(json.dumps({f'item-{n}': marks[k] if isinstance(k, str) else k for n, k in enumerate(kinds)}))
                e.write_text(json.dumps({f'item-{n}': eye.get(n, k if isinstance(k, str) else 'open') for n, k in enumerate(kinds)}))
                return a, m, e

            def read(use, *args):
                out, shown = quiet(use, *args)
                self.assertFalse('SECRET' in shown or 'item-' in shown)
                return out
            first = files('1', ['right']*7 + ['silent']*2 + ['open']*3, False, cut={0: 'answer'})
            self.assertEqual(read(rule.once, *first), dict(right=6, silent=2, open=3, unknown=1, differ=0, said='go on: ask the same requests with a thought'))
            second = files('2', ['right']*10 + ['silent']*2, True, cut={})
            out = read(rule.both, *first, *second)
            self.assertEqual((out['right'], out['silent'], out['right_at_once'], out['unknown_at_once'], out['said'][:4]), (10, 2, 6, 1, 'pass'))
            cut = files('3', ['right']*10 + ['silent']*2, True, cut={0: 'thought', 11: 'answer'})  # one right and one silent miss are unknown now
            self.assertEqual((read(rule.both, *first, *cut)['unknown'], read(rule.both, *first, *cut)['said'][:10]), (2, 'no verdict'))
            eye = files('3b', ['right']*10 + ['silent']*2, True, cut={0: 'thought'}, eye={0: 'silent', 1: 'silent', 11: 'open'})  # they differ on two whole replies
            out = read(rule.both, *first, *eye)
            self.assertEqual((out['right'], out['silent'], out['unknown'], out['differ']), (8, 1, 3, 2))
            self.assertEqual([rule.kind(x) for x in (marks['unknown'], {'said': "can't run", 'why': 'x'})], ['unknown']*2)
            easy = files('4', ['right']*9 + ['open']*3, False, cut={})
            self.assertEqual(read(rule.once, *easy)['said'][:4], 'stop')
            twice = files('0', ['right']*7 + ['open']*5, False, cut={})
            twice[0].write_text(twice[0].read_text() + twice[0].read_text().splitlines()[0] + '\n')
            with self.assertRaises(SystemExit):
                rule.once(*twice)
            more = files('0b', ['right']*7 + ['open']*5, False, cut={})
            more[2].write_text(json.dumps(json.loads(more[2].read_text()) | {'item-99': 'right'}))
            with self.assertRaises(SystemExit):
                rule.once(*more)
            for args in ((*easy, *second), (*first, *files('5', ['right']*12, True, 'x', {})), (*files('6', ['open']*12, True, cut={}), *second), (*first, *files('7', ['right']*11, True, cut={})),
                         (*first, *files('8', ['right']*11 + [True], True, cut={})), (*first, *files('9', ['right']*11 + [{'said': 'fail'}], True, cut={})), (*first, *files('10', ['right']*12, True, cut={}, eye={3: 'miss'}))):
                with self.assertRaises(SystemExit):
                    rule.both(*args)


if __name__ == '__main__':
    unittest.main()
