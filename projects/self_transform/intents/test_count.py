"""COUNT.md's script on made-up messages. usage: test_count.py [TOKENIZER.json]     Tests whose package is missing are skipped, and said to be."""
from collections import Counter
import contextlib
import csv
from hashlib import sha256
from importlib.util import find_spec
import io
import json
from math import log, sqrt
from pathlib import Path
import random
import re
import sys
import tempfile
import unittest
from unittest import mock

import count as c

TOKENIZER = sys.argv.pop(1) if len(sys.argv) > 1 and sys.argv[1].endswith('.json') else None
THINGS = 'kite boat lamp drum sock vase rake tent sled cart'.split()
ACTS = 'mend paint lend sell wash pack'.split()


def made(n, seed=1):
    """Messages about ten things. The label is the thing, but one message in eight carries another one's."""
    r, out = random.Random(seed), []
    for i in range(n):
        thing = r.choice(THINGS)
        out.append((f'{r.choice(["Please", "Could you", "I want to"])} {r.choice(ACTS)} my {thing}{r.choice(["", " today", " soon", " and the " + r.choice(THINGS)])}, {"".join(r.choices("abcdefgh", k=6))}',
                    r.choice(THINGS) if r.random() < .125 else thing))
    return out


def grams(text):
    words = re.findall(r'\w+', text.lower())
    text = re.sub(r'\s\s+', ' ', text.lower())
    return [words + [' '.join(x) for x in zip(words, words[1:])], [text[i:i + n] for n in (3, 4, 5) for i in range(len(text) - n + 1)]]


def slowly(fitting, asked):
    """The two neighbour rivals once more, written from COUNT.md without a package."""
    known, vectors = [grams(x['text']) for x in fitting], []
    for view in (0, 1):
        seen = Counter(g for x in known for g in set(x[view]))
        weight = {g: log((1 + len(known))/(1 + k)) + 1 for g, k in seen.items()}
        def unit(gs):
            v = {g: k*weight[g] for g, k in Counter(gs).items() if g in weight}
            size = sqrt(sum(x*x for x in v.values())) or 1
            return {g: x/size for g, x in v.items()}
        vectors.append(([unit(x[view]) for x in known], [unit(grams(x['text'])[view]) for x in asked]))
    out = []
    for q in range(len(asked)):
        near = []
        for k, item in enumerate(fitting):
            total = sum(sum(x*a[k].get(g, 0) for g, x in b[q].items()) for a, b in vectors)
            near.append((-total, item['label']))
        out.append([label for _, label in sorted(near)[:5]])
    return out


class Split(unittest.TestCase):
    def test_same(self):
        self.assertEqual(c.same('  Pay  12.50\tto\nBOB7 '), c.same('pay 3.9 to bob12'))
        self.assertNotEqual(c.same('pay 12'), c.same('pay 1 2'))
        self.assertNotEqual(c.same('pay bob!'), c.same('pay bob'))

    def test_parts(self):
        train = made(900)
        train += [(train[5][0].upper(), 'other'), (train[6][0] + ' ', train[6][1]), train[7]]
        sealed = [t for t, _ in made(200, 2)] + [train[9][0].lower(), train[9][0]]
        parts, facts = c.split(train, sealed)
        ids = [x['id'] for part in ('count', 'later', 'fitting') for x in parts[part]]
        self.assertEqual([len(parts['count']), len(parts['later'])], [320, 32])
        self.assertEqual(ids, sorted(ids, key=lambda i: sha256(b'tri1-intent-v1' + str(i).encode()).digest()))
        self.assertEqual(set(ids), set(range(900)) - {9})
        self.assertTrue(all((x['text'], x['label']) == train[x['id']] for part in parts.values() for x in part))
        self.assertEqual([facts[k] for k in ('training_rows', 'training_groups', 'groups_also_in_test', 'test_rows', 'test_groups', 'groups_with_conflicting_labels', 'labels')],
                         [903, 900, 1, 202, 201, 1, 11])
        self.assertEqual(facts['supply_fails'], ['a label is missing from fitting'])  # `other` is only on a later row of its group
        self.assertEqual(facts['fitting_supply'], {n: sum(x['label'] == n for x in parts['fitting']) for n in THINGS + ['other']})
        self.assertEqual(facts['parts'], dict(count=320, later=32, fitting=547))

    def test_later_labels_stay_hidden(self):
        train, sealed = made(900), [t for t, _ in made(200, 2)]
        parts, facts = c.split(train, sealed)
        a, b = next((x['id'], y['id']) for x in parts['count'] for y in parts['later'] if x['label'] != y['label'])
        other = list(train)
        other[a], other[b] = (train[a][0], train[b][1]), (train[b][0], train[a][1])  # another histogram of the 32, and the same totals for each label
        self.assertNotEqual(Counter(x['label'] for x in c.split(other, sealed)[0]['later']), Counter(x['label'] for x in parts['later']))
        self.assertEqual(c.split(other, sealed)[1], facts)  # nothing that is printed tells the two apart

    def test_supply(self):
        sealed = [t for t, _ in made(200, 2)]
        self.assertEqual(c.split(made(900), sealed)[1]['supply_fails'], [])
        self.assertEqual(c.split(made(900), sealed[:127])[1]['supply_fails'], ['the sealed test holds fewer than 128 groups'])
        self.assertEqual(c.split(made(900), sealed[:128])[1]['supply_fails'], [])
        self.assertIn('too few training groups', c.split(made(352), sealed)[1]['supply_fails'])
        self.assertEqual(len(c.split(made(900), sealed[:127] + sealed[:9])[1]['supply_fails']), 1)  # equal texts are one group
        rare = made(900)
        first = c.split(rare, sealed)[0]['count'][0]['id']  # one label only on a message of the first part
        rare[first] = rare[first][0], 'rare'
        self.assertEqual(c.split(rare, sealed)[1]['supply_fails'], ['a label is missing from fitting'])

    def test_ceiling(self):
        self.assertEqual(c.ceiling([('a', 1), ('a', 1), ('a', 2), ('A', 2), ('b', 3)]), 4)


class Rules(unittest.TestCase):
    def test_vote(self):
        self.assertEqual(c.vote(['a', 'b', 'b', 'c', 'd']), 'b')
        self.assertEqual(c.vote(['c', 'a', 'a', 'c', 'b']), 'c')
        self.assertEqual(c.vote(['d', 'c', 'b', 'a', 'e']), 'd')

    def test_verdict(self):
        good, size, counts = dict(supply_fails=[]), dict(all_examples_and_a_request=8193), dict(right=dict(nearest=200, five=290, svm=289), ceiling=320)
        self.assertEqual(c.verdict(good, size, counts)['stops'], [])
        self.assertEqual(len(c.verdict(good, size, dict(counts, ceiling=319))['stops']), 1)
        self.assertEqual(len(c.verdict(good, dict(all_examples_and_a_request=8192), counts)['stops']), 1)
        self.assertEqual(c.verdict(dict(supply_fails=['x']), size, counts)['next'], 'stop')

    def test_marks(self):
        asked = [dict(text=t, label=l) for t, l in (('p', 'a'), ('q', 'b'), ('r', 'c'), ('s', 'a'))]
        said = dict(nearest=['a', 'b', 'a', 'b'], five=['a', 'a', 'a', 'b'], svm=['a', 'b', 'c', 'b'])
        out = c.marks(asked, said, [['a'], ['b'], ['a', 'c'], ['b']])
        self.assertEqual([out['right'], out['not_all_three_agree'], out['all_three_wrong'], out['right_label_among_the_five'], out['ceiling']], [dict(nearest=2, five=1, svm=3), 2, 1, 3, 4])
        self.assertEqual([out['right_where_the_other_is_wrong'][k] for k in ('svm, not five', 'five, not svm', 'nearest, not five')], [2, 0, 1])

    def test_tokens(self):
        item = lambda t, l: dict(text=t, label=l)
        parts = dict(fitting=[item('one two', 'a'), item('three', 'b'), item('four', 'a')], later=[item('five', 'a')], count=[item('six', 'b'), item('six seven', 'a')])
        out = c.tokens(parts, lambda t: len(t.split()), lambda t: 'mark ' + t)
        self.assertEqual([out[k] for k in ('label_names', 'one_example_of_each_class', 'all_examples', 'longest_message', 'all_examples_and_a_request')], [2, 7, 20, 2, 23])


@unittest.skipUnless(find_spec('sklearn'), 'scikit-learn is missing')
class Rivals(unittest.TestCase):
    def test_neighbours(self):
        items = [dict(text=t, label=l) for t, l in made(260, 3)]
        items[1] = dict(text=items[0]['text'], label='aaa')  # an equal text, so an equal distance: label order decides
        fitting, asked = items[:200], [items[0]] + items[200:]
        said, near = c.rivals(fitting, asked)
        self.assertEqual(near, slowly(fitting, asked))
        self.assertEqual([said['nearest'], said['five']], [[x[0] for x in near], [c.vote(x) for x in near]])
        self.assertEqual(said['nearest'][0], 'aaa')

    def test_svm(self):
        items = [dict(text=t, label=l) for t, l in made(1100, 4)]
        said, _ = c.rivals(items[:800], items[800:])
        right = {k: sum(a == x['label'] for a, x in zip(v, items[800:])) for k, v in said.items()}
        self.assertGreater(right['svm'], 200)
        self.assertEqual(said, c.rivals(items[:800], items[800:])[0])

    def test_nothing_known(self):
        fitting = [dict(text=t, label=l) for t, l in made(50, 5)]
        self.assertEqual(len(c.rivals(fitting, [dict(text='?', label='kite')])[1][0]), 5)


class Whole(unittest.TestCase):
    def test_commands(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            train = [(t, THINGS[i % 10] if i % 4 == 0 else l) for i, (t, l) in enumerate(made(900))]  # so many wrong labels that no rival comes near the ceiling
            for name, rows in (('train', train), ('test', made(200, 2))):
                with open(d/(name + '.csv'), 'w', encoding='utf-8', newline='') as f:
                    csv.writer(f).writerows([('text', 'category')] + rows)
            with self.assertRaises(SystemExit):
                c.main('split', d/'train.csv', d/'test.csv', d/'work')  # not the files that the plan names
            self.assertFalse((d/'work').exists())
            files = {n: sha256((d/(n + '.csv')).read_bytes()).hexdigest() for n in ('train', 'test')}
            for wrong in (dict(files, train='0'), dict(files, test='0')):
                with mock.patch.object(c, 'SOURCES', wrong), self.assertRaises(SystemExit):
                    c.main('split', d/'train.csv', d/'test.csv', d/'work')
            patch = mock.patch.object(c, 'SOURCES', files)
            patch.start()
            self.addCleanup(patch.stop)
            shown = io.StringIO()
            with contextlib.redirect_stdout(shown):
                c.main('split', d/'train.csv', d/'test.csv', d/'work')
                if TOKENIZER and find_spec('tokenizers'):
                    c.main('tokens', d/'work', TOKENIZER)
                else:
                    (d/'work'/'tokens.json').write_text(json.dumps(dict(all_examples_and_a_request=9000)))
                if find_spec('sklearn'):
                    c.main('rivals', d/'work')
                else:
                    (d/'work'/'rivals.json').write_text(json.dumps(dict(right=dict(svm=250), ceiling=320)))
                c.main('verdict', d/'work')
            text = shown.getvalue()
            self.assertFalse([t for t, _ in made(900) + made(200, 2) if t in text])  # no message is printed
            self.assertFalse([t for t, _ in made(200, 2) for p in (d/'work').iterdir() if t in p.read_text()])  # and none of the test is written
            self.assertIn('plan the screen', text)
            with self.assertRaises(FileExistsError), contextlib.redirect_stdout(io.StringIO()):
                c.main('split', d/'train.csv', d/'test.csv', d/'work')
            with self.assertRaises(FileExistsError), contextlib.redirect_stdout(io.StringIO()):
                c.main('verdict', d/'work')


if __name__ == '__main__':
    unittest.main()
