"""even.py's files and read.py's verdicts. The runs are made up; no real answer or key of this draw is read."""
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    found = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(found)
    return found


sys.path.insert(0, str(HERE.parent/'fresh'))
fixture = load('fresh_fixture', HERE.parent/'fresh'/'test_read.py')
even = load('even_read', HERE/'read.py')
IDS, KEY, FILE = fixture.IDS, fixture.KEY, even.FILE
RECORD = dict(cached=2e-4, lanes=2, positions=6, three_pass=0.0)


def moved(name):
    return dict(moved=even.MOVED[name], off_grid=even.OFF_GRID)


class Read(unittest.TestCase):
    setUp, arm = fixture.Read.setUp, fixture.Read.arm

    def screen(self, file_wrong=(), file=210, state_wrong=()):
        base = fixture.read
        arms = {base.STOCK: self.arm('screen', base.STOCK, 400), base.STATE: self.arm('screen', base.STATE, 200, state_wrong, adapter=base.TEACHER_SHA, parity=RECORD | dict(cached=1.02e-4)),
                FILE: self.arm('screen', FILE, file, file_wrong, adapter=base.FILE_SHA, weights_moved=base.MOVED, parity=RECORD | dict(cached=9e-5))}
        (self.root/'screen'/'screen.json').write_text(json.dumps(dict(status='sealed', reason=None, skipped=dict.fromkeys(arms, 0), count=120, max_losses=3, arms=arms)))
        return fixture.digest(self.root/'screen'/'screen.json')

    def rival(self, name, steps, wrong=(), **more):
        self.arm('even-' + name, FILE, steps, wrong, **dict(adapter=even.PINS[name + '.stlr'], adapter_in='file', worker=even.PINS['bins.py'], orders=[[FILE]] * 10,
                 data=even.PINS['requests.jsonl'], weights_moved=moved(name), switch_ns=1, parity=RECORD) | more)
        return name, self.root/('even-' + name), even.lock(name, self.root/('even-' + name))

    def go(self, *runs, **screen):
        digest = self.screen(**screen)
        return even.read(self.key, self.root/'screen', digest, runs, self.draw)

    def test_more_steps_than_the_file_is_beaten_but_one_rival_does_not_settle_it(self):
        out = self.go(self.rival('r2b4', 260))
        self.assertEqual(out['rivals']['r2b4']['verdict'], 'beats')
        self.assertEqual(out['rivals']['r2b4']['file_gap']['steps'], -50 * 120)
        self.assertIsNone(out['beats_every_even_cut'])

    def test_all_five_beaten(self):
        self.assertTrue(self.go(*(self.rival(n, 260) for n in even.ORDER))['beats_every_even_cut'])

    def test_the_same_steps_is_a_tie_and_ends_it(self):
        out = self.go(self.rival('r2b4', 210))
        self.assertEqual((out['rivals']['r2b4']['verdict'], out['beats_every_even_cut']), ('ties with', False))

    def test_a_cheaper_rival_wins(self):
        self.assertEqual(self.go(self.rival('r2b4', 205))['rivals']['r2b4']['verdict'], 'loses to')

    def test_a_cheap_rival_that_lost_the_skill_is_beaten(self):
        self.assertEqual(self.go(self.rival('r2b4', 100, IDS[:4]))['rivals']['r2b4']['verdict'], 'beats')

    def test_a_cheap_rival_three_behind_is_not(self):
        self.assertEqual(self.go(self.rival('r2b4', 100, IDS[:3]))['rivals']['r2b4']['verdict'], 'loses to')

    def test_a_file_only_behind_stock_is_compared_and_the_stop_is_shown(self):
        out = self.go(self.rival('r2b4', 260), file_wrong=IDS[:1], state_wrong=IDS[1:2])
        self.assertEqual((out['stage1'], out['rivals']['r2b4']['verdict']), ('stop', 'beats'))

    def refused(self, **screen):
        with self.assertRaisesRegex(ValueError, 'did not keep the skill'):
            self.go(self.rival('r2b4', 260), **screen)

    def test_a_file_behind_the_teacher_is_not_compared(self):
        self.refused(file_wrong=IDS[:1])

    def test_a_file_that_saves_no_steps_is_not_compared(self):
        self.refused(file=400)

    def test_a_teacher_that_lost_the_skill_is_not_compared(self):
        self.refused(state_wrong=IDS[:4])

    def test_the_order_is_fixed(self):
        for names in (['r1b8'], ['r2b4', 'r3b3'], list(even.ORDER[::-1])):
            with self.assertRaisesRegex(ValueError, 'first'):
                even.read(self.key, self.root, '', [(n, '', '') for n in names])

    def test_a_run_changed_after_it_was_published_is_refused(self):
        name, folder, digest = self.rival('r2b4', 260)
        path = folder/FILE/'receipt.json'
        path.write_text(json.dumps(json.loads(path.read_text()) | dict(serve_ns=2)))
        with self.assertRaisesRegex(ValueError, 'published'):
            self.go((name, folder, digest))

    def test_runs_that_are_not_the_plans_are_refused(self):
        for n, bad in enumerate((dict(adapter='x'), dict(adapter=None), dict(data='x'), dict(worker='x'), dict(window=1153), dict(level='0.05'), dict(added='x'),
                                 dict(weights='x'), dict(adapter_in='state'), dict(weights_moved=None), dict(weights_moved=dict(moved=0, off_grid=0)),
                                 dict(orders=[[FILE]] * 9), dict(parity=RECORD | dict(three_pass=1e-9)), dict(answers='x'), dict(count=119), dict(parity=RECORD | dict(cached=999.)), dict(parity=RECORD | dict(three_pass=False)), dict(parity=RECORD | dict(lanes=0)),
                                 dict(weights_moved=even.fresh.MOVED), dict(weights_moved=moved('r1b8')), dict(switch_ns=0), dict(serve_ns=-10))):
            with self.subTest(bad), self.assertRaises(ValueError):
                self.arm(f'bad{n}/even', FILE, 260, **dict(adapter=even.PINS['r2b4.stlr'], adapter_in='file', worker=even.PINS['bins.py'], orders=[[FILE]] * 10,
                         data=even.PINS['requests.jsonl'], weights_moved=moved('r2b4'), switch_ns=1, parity=RECORD) | bad)
                even.lock('r2b4', self.root/f'bad{n}'/'even')

    def test_other_prompts_are_refused(self):
        with self.assertRaisesRegex(ValueError, 'same prompts'):
            self.go(self.other_prompts())

    def test_two_arms_may_share_a_three_pass_record(self):
        """The record is coarse, so different weights can give the same one."""
        self.assertEqual(self.go(self.rival('r2b4', 260, parity=RECORD | dict(cached=9e-5)))['rivals']['r2b4']['verdict'], 'beats')

    def other_prompts(self):
        self.arm('even-p', FILE, 260, adapter=even.PINS['r2b4.stlr'], adapter_in='file', worker=even.PINS['bins.py'], orders=[[FILE]] * 10,
                 data=even.PINS['requests.jsonl'], weights_moved=moved('r2b4'), switch_ns=1, parity=RECORD, prompts='other')
        return 'r2b4', self.root/'even-p', even.lock('r2b4', self.root/'even-p')


class Pins(unittest.TestCase):
    def test_the_runs_use_stage_1_s_inputs(self):
        for name, digest in even.PINS.items():
            if not name.endswith('.stlr'):
                self.assertEqual(digest, even.fresh.PINS[name], name)
        self.assertEqual({n for n in even.PINS if n.endswith('.stlr')}, {n + '.stlr' for n in even.ORDER})


try:
    import torch
except ImportError:
    torch = None


@unittest.skipUnless(torch, 'needs torch')
class Cut(unittest.TestCase):
    def test_every_matrix_keeps_the_same_rank_and_the_limit_holds(self):
        sys.path.insert(0, str(HERE))
        cutter = load('even_cut', HERE/'even.py')
        rng = torch.Generator().manual_seed(0)
        pairs = {(b, s): (torch.randn(8, 40, generator=rng), torch.randn(30, 8, generator=rng) * 1e-3) for b in range(2) for s in cutter.compact.SITES[:2]}
        before = cutter.compact.choose
        for rank, bits in cutter.SHAPES.values():
            blob, _ = cutter.cut(pairs, rank, bits)
            self.assertEqual({len(v[0]) for v in cutter.compact.unpack(blob).values()}, {rank})
        self.assertIs(cutter.compact.choose, before)
        with self.assertRaisesRegex(ValueError, 'too large'):
            cutter.cut(pairs, 8, 1, 400)
        with self.assertRaisesRegex(ValueError, 'rank'):
            cutter.cut(pairs, 9, 1)

    @unittest.skipUnless('ADAPTER' in os.environ, 'set ADAPTER to the folder of #3')
    def test_the_pinned_files_come_from_the_adapter(self):
        cutter = load('even_cut', HERE/'even.py')
        import adapter
        loaded = adapter.load(Path(os.environ['ADAPTER']), cutter.compact.SITES[:-1])
        for name, shape in cutter.SHAPES.items():
            self.assertEqual(sha256(cutter.cut(loaded, *shape)[0]).hexdigest(), even.PINS[name + '.stlr'])


if __name__ == '__main__':
    unittest.main()
