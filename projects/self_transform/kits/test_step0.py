"""STEP0.md's scripts on catalogs from seeds that anyone may know. usage: test_step0.py TOKENIZER.json   (the counter's test needs tokenizers)"""
import contextlib
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

import catalog
import lookup
import mark
import nearest
import words

SEEDS = 'public-1', 'public-2', 'public-3'
TOKENIZER = sys.argv.pop(1) if len(sys.argv) > 1 and sys.argv[1].endswith('.json') else None


def fields(style):
    return [s for k, v in style.items() for s in (v if isinstance(v, list) else v[0] + v[1])]


def slowly(shop, machine, serial, job, fitted):
    """The rules once more, written from STEP0.md."""
    for m in shop['machines']:
        if machine in (m['name'], m['sold_as'], m['plate']):
            starts = [r['first_serial'] for r in m['revisions'] if r['first_serial'] <= serial]
            found = next(r['kits'][job] for r in m['revisions'] if r['first_serial'] == max(starts))
            for e in m['exceptions']:
                if (e['job'], fitted.get(e['option'])) == (job, True):
                    found = e['kit']
            return shop['withdrawn'][found] if found in shop['withdrawn'] else found


class Catalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.made = {s: catalog.make(s) for s in SEEDS}

    def test_the_seed_decides(self):
        self.assertEqual(catalog.make(SEEDS[0]), self.made[SEEDS[0]])
        self.assertNotEqual(self.made[SEEDS[0]][0], self.made[SEEDS[1]][0])

    def test_no_wording_is_shared(self):
        a, b = fields(words.A), fields(words.B)
        self.assertEqual(len(set(a + b)), len(a + b))
        self.assertEqual({k: len(v) for k, v in words.A.items()}, {k: len(v) for k, v in words.B.items()})
        for style in (words.A, words.B):
            self.assertTrue(all(len(style[j]) == 4 for j in words.JOBS) and all(len(x) == 2 for o in words.OPTIONS for x in style[o]))
            for frame in style['frame']:
                self.assertEqual(sorted(re.findall(r'{(\w+)}', frame)), ['aside', 'machine', 'option', 'serial', 'trouble'])

    def test_the_catalog_is_unambiguous(self):
        for shop, _, _ in self.made.values():
            called = [re.sub(' ', '', x).lower() for m in shop['machines'] for x in (m['name'], m['sold_as'], m['plate'])]
            self.assertEqual(len(set(called)), 600)
            kits = [k for m in shop['machines'] for k in set(catalog.kits_of(m))] + list(shop['withdrawn'].values())
            self.assertEqual(len(set(kits)), len(kits))
            for m in shop['machines']:
                starts = [r['first_serial'] for r in m['revisions']]
                self.assertEqual(starts, sorted(set(starts)))
                self.assertEqual(len({e['job'] for e in m['exceptions']}), len(m['exceptions']))

    def test_pairs_differ_in_one_fact(self):
        for shop, test, _ in self.made.values():
            self.assertEqual(len(test), 32)
            said = [s + ' ' for v in words.B.values() for s in (v if isinstance(v, list) else v[0] + v[1])]
            for n in range(16):
                a, b = (t for t in test if t['pair'] == n)
                self.assertEqual(a['kind'], catalog.KINDS[n % 4])
                self.assertNotEqual(a['kit'], b['kit'])
                if a['kind'] in ('serial', 'machine'):  # one word group between the same words
                    x, y = a['message'].split(), b['message'].split()
                    gone = [w for w in x if w not in y] + [w for w in y if w not in x]
                    self.assertTrue(0 < len(gone) <= 4, gone)
                    self.assertEqual(all(re.search(r'\d{5}', w) for w in gone), a['kind'] == 'serial')
                else:
                    x, y = ({s for s in said if s in t['message'] + ' '} for t in (a, b))
                    self.assertEqual((len(x - y), len(y - x)), (1, 1))

    def test_the_rules_written_twice(self):
        import random
        rng = random.Random(5)
        for shop, _, _ in self.made.values():
            for _ in range(3000):
                m = rng.choice(shop['machines'])
                case = catalog.case_of(rng, m, rng.randrange(len(m['revisions'])), rng.choice(words.JOBS))
                self.assertEqual(catalog.right(shop, case), slowly(shop, m[rng.choice(('name', 'sold_as', 'plate'))], case['serial'], case['job'], case['fitted']))

    def test_solved_cases_hold_every_answer_and_no_test_message(self):
        for shop, test, solved in self.made.values():
            kits = {shop['withdrawn'].get(k, k) for m in shop['machines'] for k in catalog.kits_of(m)}
            self.assertEqual({s['kit'] for s in solved}, kits)
            self.assertFalse({s['message'] for s in solved} & {t['message'] for t in test})


class Solvers(unittest.TestCase):
    def test_lookup_solves_the_wordings_it_was_written_for(self):
        """Its author saw set A, so a miss here would be a fault in following the links."""
        for seed in SEEDS[1:]:  # not the catalog that its author saw
            shop, _, solved = catalog.make(seed)
            right = sum(lookup.solve(shop, s['message']) == s['kit'] for s in solved[:1500])
            self.assertGreaterEqual(right, 1485, seed)

    def test_nearest_finds_a_solved_case_again(self):
        _, _, solved = catalog.make(SEEDS[1])
        found = nearest.index(solved[:800])
        self.assertTrue(all(nearest.nearest(solved, found, s['message']) == s['kit'] for s in solved[:60]))

    def test_the_whole_way(self):
        with tempfile.TemporaryDirectory() as folder:
            out, shown = Path(folder)/'made', io.StringIO()
            with contextlib.redirect_stdout(shown):
                catalog.main('public-2', out)
                lookup.main(out/'catalog.json', out/'requests.jsonl', out/'lookup.json')
                nearest.main(out/'examples.jsonl', out/'requests.jsonl', out/'nearest.json')
                mark.main(out/'key.json', out/'lookup.json', out/'nearest.json')
            key = json.loads((out/'key.json').read_text())
            self.assertFalse(any(k['kit'] in shown.getvalue() for k in key.values()))
            self.assertTrue(all(set(json.loads(x)) == {'id', 'message'} for x in (out/'requests.jsonl').read_text().splitlines()))
            for wrong, says in ((2, 'stop'), (3, 'go on')):
                (out/'said.json').write_text(json.dumps({i: k['kit'] if n >= wrong else 'x' for n, (i, k) in enumerate(key.items())}))
                shown = io.StringIO()
                with contextlib.redirect_stdout(shown):
                    mark.main(out/'key.json', out/'said.json')
                self.assertIn(f'| {32 - wrong} of 32 |', shown.getvalue())
                self.assertIn('\n' + says, shown.getvalue())


class Page(unittest.TestCase):
    def test_the_numbers_of_the_page(self):
        here = Path(__file__).resolve().parent
        page, rows = (here/'STEP0.md').read_text(), {x.split(' | ')[0]: x.split(' | ')[1:] for x in (here/'practice.txt').read_text().splitlines()[1:4]}
        for name, row in (('lookup', '`lookup`'), ('links', '`lookup`, with the trouble and the options put in the plainest words'), ('nearest', '`nearest`')):
            mean, low, high, stops = rows[name]
            self.assertIn(f'| {row} | {mean} | {low} and {high} | {stops} of 40 |', page)
        self.assertEqual((mark.STOP, catalog.PAIRS, catalog.MACHINES), (30, 16, 200))


@unittest.skipUnless(TOKENIZER, 'no tokenizer given')
class Count(unittest.TestCase):
    def test_tables_read_back_and_a_small_one_fits(self):
        import count
        shop = catalog.make(SEEDS[0])[0]
        for machines, says in ((200, 'none fits'), (60, 'IT FITS')):
            with tempfile.TemporaryDirectory() as folder:
                file, shown = Path(folder)/'catalog.json', io.StringIO()
                file.write_text(json.dumps(shop | dict(machines=shop['machines'][:machines])))
                with contextlib.redirect_stdout(shown):
                    count.main(file, TOKENIZER)  # stops by itself if a table doesn't give the catalog back
                self.assertIn(says, shown.getvalue())


if __name__ == '__main__':
    unittest.main()
