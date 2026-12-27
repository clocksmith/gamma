"""template.py and rule.py on made-up items. No item of the test is opened. usage: python3 test_small_changes.py"""
import contextlib
import io
import json
from pathlib import Path
import tempfile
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
        room = template.BYTES - len(ITEM['message'])
        self.assertIsNone(template.refused(ITEM | dict(file='area'.ljust(room, 'x'))))
        for bad in (dict(file='area'.ljust(room + 1, 'x')), dict(file='area'.ljust(room - 1, 'x') + 'é'), dict(name='volume'), dict(message=' '), dict(file='area <|end_message|>'), dict(id='src/a.js'), dict(test='x'), dict(language='')):
            self.assertTrue(template.refused(ITEM | bad), bad)

    def test_the_file(self):
        with tempfile.TemporaryDirectory() as folder:
            items, out = Path(folder)/'items', Path(folder)/'out'
            write = lambda rows: items.write_text(''.join(json.dumps(r) + '\n' for r in rows))
            rows = [ITEM | dict(id=f'item-{n}') for n in range(12)]
            write(rows)
            _, shown = quiet(template.main, items, out)
            made = [json.loads(x) for x in out.read_text().splitlines()]
            self.assertEqual((shown, [r['id'] for r in made]), ('12 requests\n', [r['id'] for r in rows]))
            self.assertTrue(all(set(r) == {'id', 'spec', 'code', 'shown'} and len(r['shown']) == 3 for r in made))  # what the worker checks
            for bad in (rows[:11], rows[:11] + rows[:1], rows + rows[:1], rows[:11] + [ITEM | dict(name='SECRET')]):
                write(bad)
                with self.assertRaises(SystemExit) as stop:
                    template.main(items, out)
                self.assertNotIn('SECRET', str(stop.exception))


class Rule(unittest.TestCase):
    def test_lines(self):
        go = [w for w in range(13) if rule.verdict(12 - w, w, 0).startswith('go on')]
        self.assertEqual(go, list(range(3, 10)))
        self.assertEqual([rule.verdict(12 - 3 - c, 3, c)[:2] for c in range(5)], ['go', 'go', 'go', 'go', 'no'])
        self.assertEqual([rule.verdict(r, 5, 2)[:4] for r in (2, 3)], ['stop', 'go o'])  # some right only after a cut

    def test_counts(self):
        def read(kinds, marks=None):
            with tempfile.TemporaryDirectory() as folder:
                a, m = Path(folder)/'a', Path(folder)/'m'
                a.write_text(''.join(json.dumps(dict(id=f'item-{n}', answer='SECRET', ended=k != 'answer cut', think=dict(started=k != 'none', closed=k not in ('none', 'thought cut')))) + '\n' for n, (k, _) in enumerate(kinds)))
                m.write_text(json.dumps(marks or {f'item-{n}': r for n, (_, r) in enumerate(kinds)}))
                out, shown = quiet(rule.main, a, m)
                self.assertNotIn('SECRET', shown)
                self.assertNotIn('item-', shown)
                return out
        kinds = [('whole', True)]*5 + [('whole', False)]*2 + [('none', False)] + [('thought cut', False), ('answer cut', False), ('thought cut', True), ('none', True)]
        out = read(kinds)
        self.assertEqual({k: v for k, v in out.items() if k != 'said'}, dict(right=6, wrong=3, cut=3, right_after_a_cut=1, not_marked=0, without_a_thought=2))
        self.assertTrue(out['said'].startswith('go on'))
        out = read([(k, None if n == 0 else r) for n, (k, r) in enumerate(kinds)])  # one that can't be marked is the fourth
        self.assertEqual((out['right'], out['cut'], out['not_marked'], out['said'][:10]), (5, 4, 1, 'no verdict'))
        for bad in (kinds[:11], kinds + kinds[:1]):
            with self.assertRaises(SystemExit):
                read(bad)
        with self.assertRaises(SystemExit):
            read(kinds, {f'item-{n}': 'yes' for n in range(12)})


if __name__ == '__main__':
    unittest.main()
