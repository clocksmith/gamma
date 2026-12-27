"""template.py and rule.py on made-up items. No item of the test is opened. usage: python3 test_small_changes.py"""
import contextlib
from hashlib import sha256
import io
import itertools
import json
from pathlib import Path
import random
import re
import tempfile
import types
import unittest

import pilot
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
            for few in (10, 11):
                write(rows[:few])
                self.assertEqual(quiet(template.write, items, out)[1], f'{few} requests\n')
            for bad in (rows[:9], rows[:11] + rows[:1], rows + [ITEM | dict(id='item-12')], rows[:11] + [ITEM | dict(name='SECRET')], rows[:11] + [ITEM | dict(id='item-11', function='SECRET')]):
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
    for _ in range(3000):
        # near the lines, where a small fault shows
        count = rng.choice((10, 11, 12))
        right, right2 = rng.randint(count - 7, count - 2), rng.randint(count - 6, count)
        a, b = ['right']*right + ['open']*(count - right), ['right']*right2 + [rng.choice(('silent', 'silent', 'open')) for _ in range(count - right2)]
        for x in (a, b):
            for k in rng.sample(range(count), rng.choice((0, 0, 1, 2))):
                x[k] = 'unknown'
        n = lambda x, k: x.count(k)
        if module.verdict(count, n(a, 'right'), n(a, 'unknown'), n(b, 'right'), n(b, 'silent'), n(b, 'unknown')) != by_hand(a, b) or module.needed(count, n(a, 'right')) != (count - n(a, 'right') >= 4):
            return False
    return True


class Rule(unittest.TestCase):
    def test_the_verdict(self):
        self.assertTrue(agrees(rule))

    def test_the_lines(self):
        for args, said in (((8, 0, 10, 2, 0), 'pass_'), ((9, 0, 11, 1, 0), 'stop'), ((8, 0, 9, 3, 0), 'stop'), ((8, 0, 10, 1, 0), 'stop'), ((8, 0, 9, 2, 1), 'none'), ((8, 1, 11, 1, 0), 'stop'), ((7, 1, 10, 2, 0), 'pass_'), ((8, 1, 10, 2, 0), 'none'),
                           ((0, 0, 0, 12, 0), 'stop'), ((4, 0, 8, 2, 2), 'pass_')):
            self.assertEqual(rule.verdict(12, *args), said, args)
        self.assertEqual([rule.needed(*x) for x in ((12, 0), (12, 8), (12, 9), (11, 7), (11, 8), (10, 6), (10, 7))], [True, True, False, True, False, True, False])

    def test_planted_faults(self):
        text = Path(rule.__file__).read_text()
        for old, new in (('MISSES, REPAIRS, SILENT = 4, 2, 2', 'MISSES, REPAIRS, SILENT = 3, 2, 2'), ('MISSES, REPAIRS, SILENT = 4, 2, 2', 'MISSES, REPAIRS, SILENT = 4, 1, 2'), ('MISSES, REPAIRS, SILENT = 4, 2, 2', 'MISSES, REPAIRS, SILENT = 4, 2, 3'),
                         ('range(unknown + 1)', 'range(1)'), ('range(unknown2 + 1)', 'range(1)'), ('range(unknown2 - b + 1)', 'range(1)'), ('range(unknown2 - b + 1)', 'range(unknown2 + 1)'),
                         ("'none' if len(said) == 2 else ", ''), ('return count - right >= MISSES', 'return count - right > MISSES'), ('right2 + b - right - a >=', 'right2 + b - right >='), ('return count - right >=', 'return 12 - right >=')):
            self.assertEqual(text.count(old), 1, old)
            faulty = types.ModuleType('faulty')
            exec(compile(text.replace(old, new), 'faulty', 'exec'), faulty.__dict__)
            self.assertFalse(agrees(faulty), new)

    def test_the_sums(self):
        for scene in rule.SCENES.values():
            self.assertAlmostEqual(sum(scene), 1)
            self.assertAlmostEqual(sum(rule.rates(scene, .5, .1).values()), 1)
        self.assertEqual([f"{rule.rates((.25, .5, .2, .05), count=n)['pass_']:.2%}" for n in (12, 11, 10)], ['6.22%', '6.49%', '6.74%'])  # the reviewer's sums
        rng, scene, seen = random.Random(3), rule.SCENES['much help'], dict.fromkeys(rule.WORDS, 0)
        for _ in range(20000):  # the same by drawing
            kinds = rng.choices(range(4), scene, k=12)
            after = ['unknown' if rng.random() < .1 else 'right' if k in (0, 3) else 'silent' if rng.random() < .7 else 'open' for k in kinds]
            right = sum(k in (1, 3) for k in kinds)
            seen[rule.verdict(12, right, 0, *(after.count(x) for x in ('right', 'silent', 'unknown'))) if rule.needed(12, right) else 'stop'] += 1
        for k, p in rule.rates(scene, .7, .1).items():
            self.assertAlmostEqual(seen[k]/20000, p, delta=.012)

    def test_the_table_in_the_plan(self):
        plan, rows = Path('PLAN.md') if Path('PLAN.md').exists() else Path(__file__).with_name('PLAN.md'), 0
        for line in plan.read_text().splitlines():
            found = re.fullmatch(r'\| [^|:]+: (\.\d+ / \.\d+ / \.?\d+ / \.?\d+) \| (\d+)% \| (\d+)% \| (\d+)% \|', line)
            if found:
                rows += 1
                scene = tuple(map(float, found[1].split(' / ')))
                self.assertIn(scene, rule.SCENES.values())
                for shown, how in zip(found.groups()[1:], ((1, 0), (.5, 0), (1, 7/60))):
                    self.assertLess(abs(rule.rates(scene, *how)['pass_']*100 - int(shown)), .501, line)
        self.assertEqual(rows, len(rule.SCENES))

    def test_the_files(self):
        marks = dict(right={'said': 'pass'}, silent={'said': 'fail', 'silent': True, 'why': 'SECRET'}, open={'said': 'fail', 'silent': False, 'why': 'SECRET'}, unknown={'said': 'unknown', 'why': 'SECRET', 'kit': 'x'})
        with tempfile.TemporaryDirectory() as folder:
            def files(name, kinds, thinks, sha='s', cut=(), eye={}):
                a, m, e = (Path(folder)/(name + x) for x in 'ame')
                a.write_text(''.join(json.dumps(dict(id=f'item-{n}', answer='SECRET', prompt_sha=f'{sha}{n}', ended=cut.get(n) != 'answer', think=dict(started=thinks, closed=thinks and cut.get(n) != 'thought'))) + '\n' for n in range(len(kinds))))
                m.write_text(json.dumps({f'item-{n}': marks[k] if isinstance(k, str) else k for n, k in enumerate(kinds)}))
                e.write_text(json.dumps({f'item-{n}': eye.get(n, k if isinstance(k, str) else 'open') for n, k in enumerate(kinds)}))
                return a, m, e
            asked = Path(folder)/'asked'
            ask = lambda count: asked.write_text(''.join(json.dumps(dict(id=f'item-{n}')) + '\n' for n in range(count)))
            ask(12)

            def read(use, *args):
                out, shown = quiet(use, asked, *args)
                self.assertEqual(out.pop('questions'), sha256(asked.read_bytes()).hexdigest())
                self.assertFalse('SECRET' in shown or 'item-' in shown)
                return out
            first = files('1', ['right']*7 + ['silent']*2 + ['open']*3, False, cut={0: 'answer'})
            self.assertEqual(read(rule.once, *first), dict(right=6, silent=2, open=3, unknown=1, differ=0, no_mark=0, requests=12, said='go on: ask the same requests with a thought'))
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
                rule.once(asked, *twice)
            more = files('0b', ['right']*7 + ['open']*5, False, cut={})
            more[2].write_text(json.dumps(json.loads(more[2].read_text()) | {'item-99': 'right'}))
            with self.assertRaises(SystemExit):
                rule.once(asked, *more)
            for k in (1, 2):  # a doubled key, which would count for the later one, in the marks and in the reading
                sound = files('0c', ['right']*8 + ['silent']*4, False, cut={})
                self.assertEqual(read(rule.once, *sound)['said'][:5], 'go on')
                sound[k].write_text(sound[k].read_text()[:-1] + (', "item-11": {"said": "pass"}}' if k == 1 else ', "item-11": "right"}'))
                with self.assertRaisesRegex(SystemExit, 'twice'):
                    rule.once(asked, *sound)
            lost = files('0d', ['right']*8 + ['silent']*4, False, cut={})
            lost[1].write_text(json.dumps({k: v for k, v in json.loads(lost[1].read_text()).items() if k != 'item-0'}))
            out = read(rule.once, *lost)
            self.assertEqual((out['right'], out['unknown'], out['differ'], out['no_mark']), (7, 1, 0, 1))
            ten = files('0e', ['right']*6 + ['silent']*4, False, cut={})
            with self.assertRaises(SystemExit):  # a run of 12 that broke off after 10
                rule.once(asked, *ten)
            ask(10)
            self.assertEqual((read(rule.once, *ten)['requests'], read(rule.both, *ten, *files('0f', ['right']*8 + ['silent']*2, True, cut={}))['said'][:4]), (10, 'pass'))
            ask(9)
            with self.assertRaises(SystemExit):
                rule.once(asked, *files('0g', ['open']*9, False, cut={}))
            ask(12)
            for args in ((*easy, *second), (*first, *files('5', ['right']*12, True, 'x', {})), (*files('6', ['open']*12, True, cut={}), *second), (*first, *files('7', ['right']*11, True, cut={})),
                         (*first, *files('8', ['right']*11 + [True], True, cut={})), (*first, *files('9', ['right']*11 + [{'said': 'fail'}], True, cut={})), (*first, *files('10', ['right']*12, True, cut={}, eye={3: 'miss'}))):
                with self.assertRaises(SystemExit):
                    rule.both(asked, *args)


class Pilot(unittest.TestCase):
    def test_the_page_says_what_the_script_says(self):
        folder = Path(pilot.__file__).parent
        said, page = (folder/'pilot.txt').read_text(), (folder.parent/'NOT_RUN.md').read_text().split('## G1: small code changes that we make up')[1]
        want = [[str(w), *(str(x) if x else 'none' for x in pilot.longest(w, *form))] for form in pilot.FORMS.values() for w in pilot.WRITES]
        self.assertEqual([x.split(' | ') for x in re.findall(r'^\| [^|]+ \| (0\.\d+ \| .*) \|$', page, re.M)], want)
        for row in want:
            self.assertIn(' | '.join(row).replace('none', '0'), said)
        chances = [round(100*pilot.passes(pilot.SCENES[k], 3)) for k in ('no help', 'no help and hard', 'finished thoughts of the ten', 'the same, 3 in 10 right at once')]
        self.assertIn('the pilot passes {} and {} times in 100 in two scenes'.format(*sorted(chances[:2])), page)
        self.assertIn(f'It passes {chances[2]} times if', page)
        self.assertIn(f'that falls to {chances[3]}.', page)
        forms = re.findall(r'^a thought of 64 \| (\d+) \| (.*)$', said, re.M)
        self.assertEqual(re.findall(r'^\| (\d+) tokens[^|]* \| (\d \| [\d.]+ \| [\d.]+ \| [\d.]+ \| [\d.]+) \|$', page, re.M), forms)
        self.assertEqual(len(forms), 2)

    def test_the_chances_by_drawing(self):
        rng = random.Random(4)
        for once, right, silent in pilot.SCENES.values():
            seen = 0
            for _ in range(8000):
                thought = rng.choices(('right', 'silent', 'open'), (right, silent, max(0, 1 - right - silent)), k=12)
                seen += thought.count('right') >= 4 and thought.count('silent') >= 5 and sum('silent' in thought[n:n + 3] for n in (0, 3, 6, 9)) >= 3 and thought.count('right') - sum(rng.random() < once for _ in range(12)) >= 2
            self.assertAlmostEqual(seen/8000, pilot.passes((once, right, silent), 5), delta=.02)


if __name__ == '__main__':
    unittest.main()
