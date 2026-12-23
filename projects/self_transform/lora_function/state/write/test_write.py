"""write.py and read.py on made-up replies and a made-up model, and on stage 2's locked answers standing in for a file."""
from contextlib import nullcontext
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest

import read
import write

STAGE2 = read.STATE/'evidence'/'stage2'
IDS = [f'q{s:02d}-{d}' for s in range(10) for d in range(6)]
SETS = {i: i[:3] for i in IDS}


def reply(i, steps, answer='7', started=True, closed=True, ended=True):
    return dict(id=i, answer=answer, ended=ended, steps=steps, think=dict(started=started, closed=closed, tokens=steps - 5, room=700))


def arm(steps, wrong=()):
    return {i: reply(i, steps + int(i[-1]), '8' if i in wrong else '7') for i in IDS}


LOCKED = {'stock-0.1': arm(400), 'stock-brief': arm(380, IDS[:1]), 'stock-0.05': arm(370), 'state-0.1': arm(200)}


class Rules(unittest.TestCase):
    def test_each_miss_is_named(self):
        good = reply('a', 9)
        self.assertIsNone(write.miss(good, good))
        for change, why in ((dict(answer='8'), 'wrong answer'), (dict(ended=False), 'wrong answer'), (dict(started=False), 'no thought opened'),
                            (dict(closed=False), 'thought cut off')):
            self.assertEqual(write.miss(reply('a', 9, **change), good), why)

    def test_one_wrong_answer_stops(self):
        said = {i: LOCKED['state-0.1'][i] for i in IDS[:12]}
        self.assertIsNone(write.stop(said, IDS, LOCKED))
        said[IDS[3]] = reply(IDS[3], 200, '8')
        self.assertEqual(write.stop(said, IDS, LOCKED), dict(why='wrong answer', id=IDS[3]))

    def test_steps_stop_only_when_the_cheapest_rival_cannot_be_beaten(self):
        least = write.steps(LOCKED['stock-0.05'], IDS)
        said = {i: reply(i, 1) for i in IDS[:12]}
        said[IDS[0]] = reply(IDS[0], least - 11 - 48 - 1)
        self.assertIsNone(write.stop(said, IDS, LOCKED))
        said[IDS[0]] = reply(IDS[0], least - 11 - 48)
        self.assertEqual(write.stop(said, IDS, LOCKED), dict(why='steps', floor=least, cheapest_rival=least))

    def test_gaps_need_the_whole_interval_below_zero(self):
        self.assertTrue(all(g['fewer'] for g in write.gaps(LOCKED['state-0.1'], SETS, LOCKED).values()))
        uneven = {i: reply(i, 330 if int(SETS[i][1:]) else 700) for i in IDS}
        found = write.gaps(uneven, SETS, LOCKED)['stock-0.05']
        self.assertLess(found['steps'], 0)
        self.assertFalse(found['fewer'])


class Fake:
    """bins.py's names with a model that answers from a table. A layer holds one list, which a file changes and restores."""

    def __init__(self, table, broken=None):
        self.table, self.on, self.broken = table, 'stock-0.1', broken
        fake = self

        class Tokens:
            from_file = staticmethod(lambda _: Tokens())
            token_to_id = staticmethod(lambda _: 1)

        class Change:
            def __init__(self, name):
                self.name, self.moved = name, None

            def __enter__(self):
                fake.on, self.moved = self.name, dict(moved=3, off_grid=0)
                fake.weights.append(self.name)

            def __exit__(self, *_):
                fake.on = 'stock-0.1'
                if self.name != fake.broken:
                    fake.weights.pop()

        class Turn:
            def __init__(self, make):
                self.make, self.ns, self.moved = make, 0, None

            def __enter__(self):
                self.change = self.make() if self.make else nullcontext()
                self.change.__enter__()

            def __exit__(self, *exc):
                self.change.__exit__(*exc)
                self.ns, self.moved = self.ns + 1, getattr(self.change, 'moved', None)

        def check(ok, what):
            if not ok:
                raise RuntimeError(what)

        def serve(model, tok, batch, marks, out):
            with (out/'answers.jsonl').open('a') as f:
                for i, _ in batch:
                    f.write(json.dumps(fake.table[fake.on][i]) + '\n')
            fake.asked.append((fake.on, len(batch)))
            return dict(requests=len(batch))

        def log(path, row):
            with path.open('a') as f:
                f.write(json.dumps(row) + '\n')

        self.weights, self.asked, self.clock_at = [], [], 0
        self.names = dict(
            __file__=__file__, check=check, sha=lambda p: 'tok' if str(p).endswith('tokenizer.json') else sha256(Path(p).read_bytes()).hexdigest(),
            TOKENIZER='tok', Tokenizer=Tokens, SITES=['s'], torch=types.SimpleNamespace(get_num_threads=lambda: 6, __version__='t'),
            think=types.SimpleNamespace(THINK='a', END='b', MODEL='c', TEXT='d'), generate=types.SimpleNamespace(LANES=12, serve=serve, __file__=__file__),
            compact=types.SimpleNamespace(unpack=lambda blob: {(0, 's'): ([1], [1], [1])}), prompt=lambda tok, r, a, w, n: [1],
            adapter=types.SimpleNamespace(load=lambda *_: {}, Installed=lambda *_: Change('state-0.1')), cpu=types.SimpleNamespace(guard=lambda _: None, PIN='m'),
            passes=types.SimpleNamespace(Folded=lambda _: types.SimpleNamespace(layers=[{'w': fake.weights}]), qualify=lambda *_: dict(three_pass=0.0)),
            every=lambda layers: json.dumps(fake.weights), Written=lambda layers, edit: Change(fake.current()), Turn=Turn, marks=lambda s, _: s, log=log,
            write=lambda p, d: Path(p).write_text(json.dumps(d)), clock=self.tick)

    def tick(self):
        self.clock_at += 1
        return self.clock_at

    def current(self):
        """The file whose folder was made last is the one being written in."""
        return max((p for p in self.out.iterdir() if p.is_dir() and p.name in self.table), key=lambda p: list(self.table).index(p.name)).name


class Worker(unittest.TestCase):
    def go(self, files, broken=None, locked=LOCKED):
        root = Path(tempfile.mkdtemp())
        (root/'practice_hard.jsonl').write_text('{}\n{}\n')
        (root/'requests.jsonl').write_text(''.join(json.dumps(dict(id=i, set=SETS[i])) + '\n' for i in IDS))
        for a, x in locked.items():
            (root/'locked'/a).mkdir(parents=True)
            (root/'locked'/a/'answers.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in x.values()))
        paths = []
        for n, name in enumerate(files):
            paths.append(root/(name + '.stlr'))
            paths[-1].write_bytes(b'x' * (n + 1))
        fake = Fake({**LOCKED, **files}, broken)
        fake.out = root/'out'
        module = types.ModuleType('bins')
        module.__dict__.update(fake.names)
        here, before, home = os.getcwd(), sys.modules.get('bins'), os.environ.get('MODEL')
        os.environ['MODEL'], sys.modules['bins'] = str(root), module
        os.chdir(root)
        try:
            write.execute(types.SimpleNamespace(output=fake.out, requests=root/'requests.jsonl', locked=root/'locked', files=paths, adapter=root,
                                                count=60, window=1152, answer=64))
        finally:
            os.chdir(here)
            sys.modules.pop('bins') if before is None else sys.modules.update(bins=before)
            os.environ.pop('MODEL') if home is None else os.environ.update(MODEL=home)
        key = {i: dict(expected='7', set=SETS[i], depth=int(i[-1])) for i in IDS}
        return fake, json.loads((fake.out/'result.json').read_text()), read.read(key, fake.out, root/'locked')

    def test_the_first_file_that_holds_ends_the_run(self):
        fake, told, found = self.go({'small': arm(210, IDS[14:15]), 'middle': arm(220), 'large': arm(205)})
        self.assertEqual((told['chosen'], told['not_asked']), ('middle', ['large']))
        self.assertEqual([n for a, n in fake.asked if a == 'small'], [12, 12])  # the miss is in the second batch
        self.assertEqual(sum(n for a, n in fake.asked if a == 'middle'), 60)
        self.assertFalse((fake.out/'small'/'receipt.json').exists())
        self.assertTrue(found['valid'])
        self.assertEqual(found['chosen'], 'middle')
        self.assertEqual((found['files']['small']['right'], found['files']['small']['asked']), (23, 24))
        self.assertAlmostEqual(found['files']['middle']['share_of_saving'], .9)
        self.assertEqual(found['files']['middle']['gap_to_teacher']['steps'], 20 * 60)

    def test_no_file_holds(self):
        _, told, found = self.go({'small': arm(210, IDS[:1]), 'middle': arm(2000)})
        self.assertIsNone(told['chosen'])
        self.assertEqual(told['files']['middle']['stop']['why'], 'steps')
        self.assertTrue(found['valid'])
        self.assertIsNone(found['chosen'])

    def test_a_changed_replay_ends_the_run(self):
        locked = {**LOCKED, 'state-0.1': {**LOCKED['state-0.1'], IDS[0]: reply(IDS[0], 201)}}
        with self.assertRaisesRegex(RuntimeError, 'locked replies of state-0.1'):
            self.go({'small': arm(210)}, locked=locked)

    def test_a_file_that_is_not_undone_ends_the_run(self):
        with self.assertRaisesRegex(RuntimeError, 'bytes after undo small'):
            self.go({'small': arm(210)}, broken='small')


class Locked(unittest.TestCase):
    """Stage 2's own answers, on the 60 questions, standing in for a file. Which are right was read from its locked answers."""

    def setUp(self):
        self.locked = {a: read.state.rows(STAGE2/a/'answers.jsonl') for a in (*write.RIVALS, write.TEACHER, 'file-0.1')}
        self.ids = [i for i in self.locked['state-0.1'] if int(i.split('::')[0][-4:]) < 10]
        self.sets = {i: i.split('::')[0] for i in self.ids}

    def test_sixty_questions_in_ten_sets_and_the_known_totals(self):
        self.assertEqual((len(self.ids), len(set(self.sets.values()))), (60, 10))
        self.assertEqual([write.steps(self.locked[a], self.ids) for a in (*write.RIVALS, write.TEACHER)], [25823, 24255, 24167, 14463])

    def test_the_adapter_itself_would_hold(self):
        said = {i: self.locked['state-0.1'][i] for i in self.ids}
        self.assertIsNone(write.stop(said, self.ids, self.locked))
        self.assertTrue(all(g['fewer'] for g in write.gaps(said, self.sets, self.locked).values()))

    def test_swift_s_file_would_not(self):
        said = {i: self.locked['file-0.1'][i] for i in self.ids}
        self.assertIsNotNone(write.stop(said, self.ids, self.locked))


if __name__ == '__main__':
    unittest.main()
