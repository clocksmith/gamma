"""Exercise the staged worker, seal and decision with a tiny fake decoder. No model, private evidence or network."""
import contextlib
import itertools
import json
import os
import runpy
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

from screen_bins import STOCK, SWIFT, FILE, STATE, impossible, parse, screen, step_cap
from read_screen import read
from test_bins import bins

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from helper_screen.common import log, sha, write  # noqa: E402


class Bounds(unittest.TestCase):
    def test_pinned_decoder_reaches_both_bounds(self):
        # Use generate.serve itself, replacing only the cache and model predictions.
        from helper_screen import common
        cache = NS(prefill=lambda *x: None, step=lambda *x: None)
        standins = dict(cpu=NS(), think=NS(), common=common, inkling=NS(TOKENIZER=''),
                        long=NS(Long=lambda *x: cache, Plain=None), passes=NS(Folded=None, qualify=None))
        with patch.dict(sys.modules, standins):
            serve = runpy.run_path(str(ROOT.parent/'wgsl/generate.py'))['serve']
        tok = NS(decode=lambda *x, **kwargs: '')
        with tempfile.TemporaryDirectory() as tmp:
            for window, answer in ((12, 4), (17, 2), (81, 64)):
                serve.__globals__.update(WINDOW=window, ANSWER=answer)
                for first, rest, total in [(9, 5, 1), (1, 9, step_cap(window, 2))]:
                    stream = itertools.chain([first], itertools.repeat(rest))
                    model = NS(top=lambda x: [next(stream)], read=lambda *x: [0])
                    record = serve(model, tok, [('q', [0, 0])], (1, 2, 3, 4, 5), Path(tmp))
                    self.assertEqual(record['steps'], total)

    def test_every_feasible_completion_survives(self):
        # All asynchronous prefixes of two questions per arm with 1..3 steps per question.
        arms = STOCK, SWIFT, FILE
        for totals in itertools.product(itertools.product(range(1, 4), repeat=2), repeat=3):
            if min(sum(totals[0]) - sum(t) for t in totals[1:]) <= 0:
                continue
            for counts in itertools.product(range(3), repeat=3):
                prefix = {a: sum(t[:n]) for a, t, n in zip(arms, totals, counts)}
                left = dict(zip(arms, (2 - n for n in counts)))
                self.assertIsNone(impossible(prefix, left, left[STOCK] * 3, prefix))

    def test_ties_fail_only_for_required_comparisons(self):
        self.assertIsNone(impossible({STOCK: 8, SWIFT: 6}, {STOCK: 0, SWIFT: 0}, 0, {STOCK: 4, SWIFT: 10}))
        for arm in [STATE, FILE]:
            self.assertEqual(impossible({STOCK: 8, arm: 6}, {STOCK: 0, arm: 0}, 0, {STOCK: 4, arm: 4})['metric'], 'serve_ns')
            self.assertIsNone(impossible({STOCK: 8, arm: 6}, {STOCK: 1, arm: 0}, 2, {STOCK: 4, arm: 40}))
            self.assertEqual(impossible({STOCK: 8, arm: 9}, {STOCK: 1, arm: 1}, 2, {STOCK: 4, arm: 2})['metric'], 'steps')
        # Beside a file, a slow teacher does not end the screen, but a slow file or a teacher without a step saving does.
        done = {STOCK: 0, STATE: 0, FILE: 0}
        self.assertIsNone(impossible({STOCK: 8, STATE: 6, FILE: 6}, done, 0, {STOCK: 4, STATE: 9, FILE: 3}))
        self.assertEqual(impossible({STOCK: 8, STATE: 6, FILE: 6}, done, 0, {STOCK: 4, STATE: 3, FILE: 4})['arm'], FILE)
        self.assertEqual(impossible({STOCK: 8, STATE: 8, FILE: 6}, done, 0, {STOCK: 4, STATE: 3, FILE: 3})['arm'], STATE)


class Worker(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(contextlib.chdir(tmp))
        self.enterContext(patch.dict(os.environ, MODEL=tmp))
        self.out = Path('out')
        self.key = Path('key')
        self.inputs = Path('requests')
        self.steps = {STOCK: 6, SWIFT: 4, FILE: 3, STATE: 4}
        self.calls, self.errors, self.active, self.now = [], set(), None, 0
        for f in ['adapter_model.safetensors', 'tokenizer.json', 'edit']:
            Path(f).write_text(f)
        Path('practice_hard.jsonl').write_text('{}\n{}\n')
        for i in range(5):
            log(self.inputs, dict(id=str(i), messages=[], depth=i, set=i))
        write(self.key, {str(i): dict(expected='1', depth=i, set=i) for i in range(5)})
        self.draw = Path('draw')
        self.pair()
        self.args = parse(['out', 'requests', '--window', '14', '--answer', '2', '--max-losses', '1',
                           '--swift', '.', '--file', 'edit'])
        b = self.b = NS(**vars(bins))
        b.sha, b.log, b.write = sha, log, write
        b.clock = lambda: self.now
        self.enterContext(patch.object(bins, 'clock', b.clock))
        b.Tokenizer = NS(from_file=lambda _: NS(token_to_id=lambda s: 1))
        b.TOKENIZER = sha('tokenizer.json')
        b.torch = NS(get_num_threads=lambda: 6, __version__='fixture')
        b.prompt = lambda *x: [0, 0]  # each request can consume at most ten steps
        b.cpu = NS(PIN='test', guard=lambda x: None)
        b.passes = NS(Folded=lambda _: NS(layers=[{}]), qualify=lambda *x: {})
        b.generate = NS(__file__=ROOT.parent/'wgsl/generate.py', LANES=2, serve=self.serve)
        b.adapter = NS(load=lambda *x: STATE, Installed=self.install)
        b.swift_pairs = lambda _: SWIFT
        b.compact = NS(unpack=lambda _: FILE)
        b.Written = self.install
        b.every = lambda _: self.active or 'stock'

    def install(self, layers, kind):
        change = self.change(kind)
        change.moved = {'moved': 1}
        return change

    @contextlib.contextmanager
    def change(self, kind):
        self.active = kind
        self.now += 1
        try:
            yield
        finally:
            self.active = None
            self.now += 1

    def serve(self, model, tok, chunk, special, out):
        a = out.name
        self.assertEqual(self.active or STOCK, a)
        self.calls.append(a)
        steps = self.steps[a]
        self.now += steps * 10
        for i, _ in chunk:
            log(out/'answers.jsonl', dict(id=i, answer='0' if (a, i) in self.errors else '1', steps=steps,
                                          ended=True, think=dict(started=True, closed=True, tokens=1)))
        return dict(requests=len(chunk), steps=steps * len(chunk))

    def pair(self):
        self.draw.write_text(json.dumps(dict(requests=sha(self.inputs), key=sha(self.key))))

    def grade(self):
        return read(self.out, sha(self.out/'screen.json'), self.key, self.draw)

    def test_a_key_or_a_run_from_another_draw_is_refused(self):
        # Every arm is wrong by the true key. Another draw's key has the same ids and would make them all right.
        write(Path('true'), {str(i): dict(expected='9', depth=i, set=i) for i in range(5)})
        other, self.key = self.key, Path('true')
        self.pair()
        screen(self.b, self.args)
        self.assertEqual({t['right'] for t in self.grade()['totals'].values()}, {0})
        self.key = other
        with self.assertRaisesRegex(ValueError, 'lock mismatch key'):
            self.grade()
        self.key = Path('true')
        self.draw.write_text(json.dumps(dict(requests='other', key=sha(self.key))))
        with self.assertRaisesRegex(ValueError, 'another draw'):
            self.grade()

    def test_three_way_rotation_ends_at_qualification_only(self):
        result = screen(self.b, self.args)
        self.assertEqual(result['status'], 'sealed')
        self.assertEqual(self.calls, [STOCK, SWIFT, FILE, SWIFT, FILE, STOCK, FILE, STOCK, SWIFT])
        grade = self.grade()
        self.assertEqual(grade['next_action'], 'qualify')
        self.assertEqual(grade['totals'][FILE]['serve_ns'], 96)
        with self.assertRaises(FileExistsError):
            screen(self.b, self.args)

    def test_state_screen_stands_alone(self):
        self.args.state, self.args.swift, self.args.file = Path('.'), None, None
        screen(self.b, self.args)
        self.assertEqual(set(self.calls), {STOCK, STATE})
        self.assertEqual(self.grade()['next_action'], 'qualify')

    def with_state(self):
        self.args.state, self.args.swift = Path('.'), None

    def test_state_beside_a_file_rotates_and_qualifies(self):
        self.with_state()
        result = screen(self.b, self.args)
        self.assertEqual(result['status'], 'sealed')
        self.assertEqual(self.calls, [STOCK, STATE, FILE, STATE, FILE, STOCK, FILE, STOCK, STATE])
        grade = self.grade()
        self.assertEqual(grade['next_action'], 'qualify')
        self.assertEqual(set(grade['checks']), {STATE + ' fewer steps', STATE + ' close to stock', FILE + ' fewer steps', FILE + ' fewer seconds',
                                                'matches teacher', 'matches stock'})

    def test_a_file_that_loses_one_question_to_state_stops(self):
        self.with_state()
        self.errors.update({(FILE, '0'), (STOCK, '1')})
        screen(self.b, self.args)
        grade = self.grade()
        self.assertEqual(grade['next_action'], 'stop')
        self.assertTrue(grade['checks']['matches stock'])
        self.assertFalse(grade['checks']['matches teacher'])

    def test_state_with_too_many_losses_stops_a_perfect_file(self):
        self.with_state()
        self.errors.update({(STATE, '0'), (STATE, '1')})
        screen(self.b, self.args)
        grade = self.grade()
        self.assertEqual(grade['next_action'], 'stop')
        self.assertEqual([k for k, ok in grade['checks'].items() if not ok], [STATE + ' close to stock'])

    def test_a_hopeless_file_beside_state_is_stopped_and_removed(self):
        self.with_state()
        self.steps.update({STOCK: 1, STATE: 1, FILE: 10})
        self.assertEqual(screen(self.b, self.args)['reason']['arm'], FILE)
        self.assertIsNone(self.active)
        self.assertFalse(list(self.out.glob('*/receipt.json')))

    def test_command_lines(self):
        base = ['out', 'requests', '--window', '14', '--answer', '2', '--max-losses', '1']
        for more in (['--swift', '.', '--file', 'edit'], ['--state', '.', '--file', 'edit'], ['--state', '.']):
            parse(base + more)
        for more in (['--swift', '.'], ['--file', 'edit'], ['--swift', '.', '--state', '.', '--file', 'edit'], []):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(None):
                parse(base + more)

    def test_stop_after_edit_removes_it_and_skips_unneeded_work(self):
        self.steps.update({STOCK: 1, SWIFT: 1, FILE: 10})
        result = screen(self.b, self.args)
        self.assertEqual(result['reason'], dict(arm=FILE, metric='steps', minimum=41, stock_maximum=32))
        self.assertEqual(result['skipped'], {STOCK: 3, SWIFT: 1, FILE: 1})
        self.assertIsNone(self.active)
        self.assertEqual(self.calls[-1], FILE)
        self.assertFalse(list(self.out.glob('*/receipt.json')))

    def test_hopeless_teacher_skips_remaining_file_batches(self):
        self.steps.update({STOCK: 1, SWIFT: 10})
        result = screen(self.b, self.args)
        self.assertEqual(result['status'], 'stopped')
        self.assertEqual(result['reason']['arm'], SWIFT)
        self.assertIsNone(self.active)
        self.assertGreater(result['skipped'][FILE], 0)
        self.assertFalse(list(self.out.glob('*/receipt.json')))
        self.key.unlink()
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            self.grade()

    def test_matching_an_imperfect_teacher_cannot_excuse_a_loss_to_stock(self):
        self.errors.update({(FILE, '0'), (SWIFT, '0')})
        screen(self.b, self.args)
        grade = self.grade()
        self.assertEqual(grade['next_action'], 'stop')
        self.assertTrue(grade['checks']['matches teacher'])
        self.assertFalse(grade['checks']['matches stock'])

    def test_file_loses_one_question_to_stock_and_teacher(self):
        self.errors.add((FILE, '0'))
        screen(self.b, self.args)
        grade = self.grade()
        self.assertEqual(grade['next_action'], 'stop')
        self.assertFalse(grade['checks']['matches stock'])
        self.assertFalse(grade['checks']['matches teacher'])

    def test_missing_weight_change_cannot_advance(self):
        self.b.Written = lambda layers, edit: self.change(edit)
        screen(self.b, self.args)
        with self.assertRaisesRegex(ValueError, 'no edit'):
            self.grade()

    def test_locks_cover_receipts_and_answers(self):
        screen(self.b, self.args)
        with self.assertRaisesRegex(ValueError, 'lock mismatch'):
            read(self.out, 'wrong', self.key, self.draw)
        (self.out/FILE/'answers.jsonl').write_text('')
        with self.assertRaisesRegex(ValueError, 'invalid arm'):
            self.grade()
        (self.out/STOCK/'receipt.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'lock mismatch'):
            self.grade()

    def test_decoder_error_and_failed_restoration_cannot_seal(self):
        self.steps[FILE] = 11
        with self.assertRaisesRegex(RuntimeError, 'decoder counters'):
            screen(self.b, self.args)
        self.assertIsNone(self.active)
        self.assertFalse((self.out/'screen.json').exists())
        self.args.output = Path('damaged')
        self.steps[FILE] = 3
        self.b.every = lambda _: 'bad' if len(self.calls) > 3 else 'start'
        with self.assertRaisesRegex(RuntimeError, 'bytes after undo'):
            screen(self.b, self.args)
        self.assertFalse((self.args.output/'screen.json').exists())

    def test_reject_key_fields_before_loading(self):
        log(self.inputs, dict(id='other', expected='secret', messages=[], depth=1, set=1))
        with self.assertRaisesRegex(RuntimeError, 'public bin requests'):
            screen(self.b, self.args)
        self.assertFalse(self.out.exists())


if __name__ == '__main__':
    unittest.main()
