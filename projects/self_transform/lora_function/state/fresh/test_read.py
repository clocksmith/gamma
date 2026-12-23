"""read.py on made-up runs: what passes PLAN.md's six checks and what does not. No real answer or key of this draw is read. The last
test replays rank 4's locked nearby run as if it were this file's, when NEAR_KEY names the nearby key."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import read

DEPTHS = (1, 2, 4, 6, 8, 10)
KEY = {f'q{s:02d}-{d}': dict(expected=str(d), depth=d, set=s) for s in range(20) for d in DEPTHS}
IDS = list(KEY)
SCREEN = [read.STOCK, read.STATE, read.FILE]
CLEAN = dict(cached=1e-4, lanes=2, positions=6, three_pass=0.0)


def turns(arms):
    return [arms[n % len(arms):] + arms[:n % len(arms)] for n in range(10)]


SAME = dict(**read.ENGINE, prompts='p', worker=read.PINS['screen_bins.py'], bins=read.PINS['bins.py'], orders=turns(SCREEN), parity=CLEAN)


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


class Read(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.key, self.draw, self.change, self.sealed = self.root/'key.json', self.root/'draw.json', {}, {}
        self.after_lock = None
        self.key.write_text(json.dumps(KEY))
        self.draw.write_text(json.dumps(dict(requests='r', key=digest(self.key))))

    def arm(self, folder, name, steps, wrong=(), seconds=None, **more):
        out = self.root/folder/name
        out.mkdir(parents=True)
        (out/'answers.jsonl').write_text(''.join(json.dumps(dict(
            id=i, answer='x' if i in wrong else KEY[i]['expected'], ended=True, steps=steps + KEY[i]['depth'],
            think=dict(started=True, closed=True, tokens=steps))) + '\n' for i in IDS))
        receipt = {**SAME, 'data': 'r', 'arm': name, 'adapter': None, 'level': '0.1', 'added': '', 'weights_moved': None, 'switch_ns': 0,
                   'steps': steps * 120 + sum(k['depth'] for k in KEY.values()), 'serve_ns': (seconds or steps) * 10**9, 'answers': digest(out/'answers.jsonl'), **more,
                   **self.change.get(name, {})}
        (out/'receipt.json').write_text(json.dumps(receipt))
        return digest(out/'receipt.json')

    def pair(self, everywhere=None, sealed=None, **changed):
        """A run that passes, except for one change: in every screen receipt, in screen.json, or in the receipts of the arms named."""
        for folder in ('screen', 'rivals'):
            shutil.rmtree(self.root/folder, ignore_errors=True)
        self.change = {**{a: everywhere or {} for a in SCREEN}, **{a.replace('_', '-'): v for a, v in changed.items()}}
        self.sealed = sealed or {}
        try:
            return self.go()
        finally:
            self.change, self.sealed = {}, {}

    def go(self, file=210, file_wrong=(), state=200, state_wrong=(), stock_wrong=(), brief=380, brief_wrong=(), half=390, half_wrong=(), near=True,
           stage2=True, sha=read.FILE_SHA, seconds=None, half_level='0.05'):
        arms = {read.STOCK: self.arm('screen', read.STOCK, 400, stock_wrong), read.STATE: self.arm('screen', read.STATE, state, state_wrong, adapter=read.TEACHER_SHA),
                read.FILE: self.arm('screen', read.FILE, file, file_wrong, seconds, adapter=sha, switch_ns=10**10, weights_moved=read.MOVED)}
        (self.root/'screen'/'screen.json').write_text(json.dumps(dict(status='sealed', reason=None, skipped=dict.fromkeys(arms, 0), count=120, max_losses=3, arms=arms) | self.sealed))
        rival = dict(worker=read.PINS['bins.py'], orders=turns(list(read.RIVALS)))
        self.arm('rivals', 'stock-brief', brief, brief_wrong, added=read.RIVALS['stock-brief'][1], prompts='brief', **rival)
        self.arm('rivals', 'stock-0.05', half, half_wrong, level=half_level, prompts='half', **rival)
        nearby = self.root/'nearby'
        for name in ('checks.json', 'near-111/receipt.json', 'near-think-111/receipt.json'):
            (nearby/name).parent.mkdir(parents=True, exist_ok=True)
            (nearby/name).write_text(name)
        second = read.lock(self.root/'rivals', nearby)
        if self.after_lock:
            self.after_lock()
        with patch.object(read, 'nearby', lambda *x: dict(counts=near is not None, holds=bool(near))):
            return read.read(self.key, self.root/'screen', digest(self.root/'screen'/'screen.json'),
                             (self.root/'rivals', 'k', 's', nearby, second) if stage2 else (), self.draw)

    def test_all_six_hold(self):
        out = self.go()
        self.assertTrue(out['all_six'])
        self.assertAlmostEqual(out['stage1']['file']['share_of_saving'], .95)
        self.assertEqual(out['stage1']['file']['gap_to_teacher']['steps'], 1200)
        self.assertEqual(out['stage1']['file']['against_teacher'], dict(gained=0, lost=0))
        self.assertEqual(out['stage1']['by_depth'][read.FILE][10], dict(right=20, steps=20 * 220, opened=20, cut=0))
        self.assertEqual(out['close_rivals'], list(read.RIVALS))
        # 190 s saved with 10 s of switching counted, so 200/120 s a question against 1 s a batch of switching.
        self.assertEqual(out['stage1']['file']['repays_after_questions'], .6)

    def test_stage_1_alone_leaves_the_rest_open(self):
        out = self.go(stage2=False)
        self.assertEqual(out['checks'], {'stage 1': True, 'beats rivals': None, 'nearby': None})
        self.assertIsNone(out['all_six'])

    def test_one_fewer_right_than_the_teacher_ends_it(self):
        self.assertFalse(self.go(file_wrong=IDS[:1], stock_wrong=IDS[:1], stage2=False)['all_six'])

    def test_one_fewer_right_than_stock_ends_it(self):
        self.assertFalse(self.go(file_wrong=IDS[:1], state_wrong=IDS[:1], stage2=False)['all_six'])

    def test_slower_than_stock_ends_it(self):
        self.assertFalse(self.go(seconds=401, stage2=False)['all_six'])

    def test_stage_2_is_not_read_after_a_stop(self):
        with self.assertRaisesRegex(ValueError, 'did not earn'):
            self.go(file_wrong=IDS[:1])

    def test_a_close_cheaper_rival_blocks(self):
        out = self.go(half=150, half_wrong=IDS[:3])
        self.assertTrue(out['rivals']['stock-0.05']['close'])
        self.assertFalse(out['checks']['beats rivals'] or out['all_six'])

    def test_a_cheaper_rival_that_is_not_close_does_not_block(self):
        out = self.go(half=150, half_wrong=IDS[:4])
        self.assertFalse(out['rivals']['stock-0.05']['close'])
        self.assertTrue(out['all_six'])

    def test_no_close_rival_is_said(self):
        out = self.go(brief_wrong=IDS[:4], half_wrong=IDS[:4])
        self.assertTrue(out['all_six'])
        self.assertEqual(out['close_rivals'], [])

    def test_what_the_file_gains_and_loses_against_the_teacher_is_told(self):
        out = self.go(file_wrong=IDS[:2], state_wrong=IDS[2:4], stock_wrong=IDS[:2])
        self.assertTrue(out['all_six'])
        self.assertEqual(out['stage1']['file']['against_teacher'], dict(gained=2, lost=2))

    def test_stage_2_changed_after_it_was_published_is_refused(self):
        """The key is open by then: breaking four of a cheap rival's answers would stop it from being close."""
        def spoil():
            path, receipt = self.root/'rivals'/'stock-0.05'/'answers.jsonl', self.root/'rivals'/'stock-0.05'/'receipt.json'
            lines = [json.loads(x) for x in path.read_text().splitlines()]
            path.write_text(''.join(json.dumps(r | (dict(answer='x') if r['id'] in IDS[:4] else {})) + '\n' for r in lines))
            receipt.write_text(json.dumps(json.loads(receipt.read_text()) | dict(answers=digest(path))))
        self.assertFalse(self.go(half=150)['all_six'])
        for folder in ('screen', 'rivals'):
            shutil.rmtree(self.root/folder)
        self.after_lock = spoil
        with self.assertRaisesRegex(ValueError, 'not what was published'):
            self.go(half=150)

    def test_nearby_losses_block(self):
        self.assertFalse(self.go(near=False)['all_six'])

    def test_a_nearby_run_that_does_not_count_is_refused(self):
        with self.assertRaisesRegex(ValueError, 'does not count'):
            self.go(near=None)

    def test_other_weights_or_a_wrong_rival_are_refused(self):
        with self.assertRaisesRegex(ValueError, 'file-0.1 is not PLAN.md.s run: adapter'):
            self.go(sha='other')
        shutil.rmtree(self.root/'screen')
        shutil.rmtree(self.root/'rivals')
        with self.assertRaisesRegex(ValueError, 'stock-0.05 is not PLAN.md.s run: level'):
            self.go(half_level='0.1')

    def test_a_screen_whose_arms_agree_on_the_wrong_thing_is_refused(self):
        self.assertTrue(self.pair()['all_six'])
        dirty = CLEAN | dict(three_pass=99.0)
        for name, value in dict(window=600, level='0.2', added=' Be brief.', answer_cap=32, lanes=6, threads=12, torch='other', model='other', tokenizer='other',
                                weights='other', worker='other', bins='other', parity=dirty, orders=[SCREEN] * 10).items():
            with self.subTest(name), self.assertRaisesRegex(ValueError, 'is not PLAN.md.s run: ' + name):
                self.pair(everywhere={name: value})
        with self.assertRaisesRegex(ValueError, 'orders'):
            self.pair(everywhere=dict(orders=turns(SCREEN)[:9]))
        with self.assertRaisesRegex(ValueError, 'file-0.1 is not PLAN.md.s run: weights_moved'):
            self.pair(**{read.FILE: dict(weights_moved=dict(moved=1, off_grid=0))})
        with self.assertRaisesRegex(ValueError, 'stock-0.1 is not PLAN.md.s run: adapter'):
            self.change = {read.STOCK: dict(adapter=read.TEACHER_SHA)}
            shutil.rmtree(self.root/'screen')
            shutil.rmtree(self.root/'rivals')
            self.go()

    def test_stage_1_is_checked_without_the_key(self):
        """A refusal after the key is open would waste the questions, and any repair would look made to fit."""
        self.go(stage2=False)
        self.key.unlink()
        self.assertEqual(set(read.checked(self.root/'screen', digest(self.root/'screen'/'screen.json'), self.draw)[0]), set(SCREEN))
        with self.assertRaises(FileNotFoundError):
            read.read(self.key, self.root/'screen', digest(self.root/'screen'/'screen.json'), (), self.draw)
        for changed, said in ((dict(window=600), 'window'), (dict(steps=1), 'do not add up')):
            shutil.rmtree(self.root/'screen')
            shutil.rmtree(self.root/'rivals')
            self.change = {a: changed for a in SCREEN}
            with self.subTest(changed), self.assertRaisesRegex(ValueError, said):
                self.go(stage2=False)

    def test_a_screen_sealed_under_looser_rules_is_refused(self):
        for changed in (dict(max_losses=50), dict(count=12), dict(count=12, max_losses=50)):
            with self.subTest(changed), self.assertRaisesRegex(ValueError, '3 losses allowed'):
                self.pair(everywhere=dict(count=changed.get('count', 120)), sealed=changed)

    def test_a_rival_from_another_run_is_refused(self):
        for name, value in dict(arm='stock-0.1', worker='other', parity=CLEAN | dict(three_pass=99.0), window=600, data='other', adapter=read.FILE_SHA,
                                weights='other', orders=turns(SCREEN), added=' Think in under 30 words.').items():
            with self.subTest(name), self.assertRaisesRegex(ValueError, 'stock-brief is not PLAN.md.s run: ' + name):
                self.pair(stock_brief={name: value})
        with self.assertRaisesRegex(ValueError, 'lock mismatch stock-brief'):
            self.pair(stock_brief=dict(answers='other'))
        with self.assertRaisesRegex(ValueError, 'same prompts'):
            self.pair(stock_brief=dict(prompts='p'))

    def test_real_receipts_pass(self):
        """Stage 2's locked receipts, with only the turns and the draw changed to this plan's, so the checks fit what the workers really write."""
        real = {a: json.loads((read.ROOT/'state'/'evidence'/'stage2'/a/'receipt.json').read_text()) for a in (read.STOCK, read.STATE, *read.RIVALS)}
        for a, (level, added) in read.RIVALS.items():
            read.held(real[a] | dict(orders=turns(list(read.RIVALS))), list(read.RIVALS), arm=a, level=level, added=added, worker=read.PINS['bins.py'])
        for a, adapter in ((read.STOCK, None), (read.STATE, read.TEACHER_SHA)):
            read.held(real[a] | dict(orders=turns(SCREEN)), SCREEN, arm=a, adapter=adapter)

    def test_another_draw_s_key_is_refused(self):
        self.go()
        self.key.write_text(json.dumps(KEY, indent=1))
        with self.assertRaisesRegex(ValueError, 'lock mismatch'):
            read.read(self.key, self.root/'screen', digest(self.root/'screen'/'screen.json'), (), self.draw)

    def test_the_published_draw_is_well_formed(self):
        self.assertEqual({k: len(v) for k, v in json.loads((read.HERE/'draw.json').read_text()).items()}, dict(requests=64, key=64))

    @unittest.skipUnless(os.environ.get('NEAR_KEY'), 'NEAR_KEY names the nearby key')
    def test_rank_4_s_nearby_run_read_as_this_file_s(self):
        stock, near1 = read.ROOT/'ceam'/'evidence'/'stock1', read.ROOT/'swift'/'more'/'evidence'/'near1'
        copy = self.root/'near'
        shutil.copytree(near1, copy)
        for name in ('near-111', 'near-think-111'):
            path = copy/name/'receipt.json'
            path.write_text(json.dumps(json.loads(path.read_text()) | dict(adapter=read.FILE_SHA)))
        installed = json.loads((near1/'checks.json').read_text())['adapter']
        out = read.nearby(os.environ['NEAR_KEY'], stock, copy, installed)
        self.assertTrue(out['counts'] and out['holds'])
        for arm in ('near', 'near-think'):
            for k in ('gained', 'lost'):
                self.assertEqual(sum(d[k] for d in out[arm]['by_kind'].values()), out[arm][k])
        self.assertFalse(read.nearby(os.environ['NEAR_KEY'], stock, near1, installed)['counts'])
        with self.assertRaisesRegex(ValueError, 'lock mismatch'):
            read.nearby(self.key, stock, copy, installed)
        with self.assertRaisesRegex(ValueError, 'did not hold the weights'):
            read.nearby(os.environ['NEAR_KEY'], stock, copy, installed | dict(cached=1e-4))

    def test_one_set_of_weights_has_one_three_pass_record(self):
        """What the nearby check rests on: the same weights gave the same record in two processes. These five differ, but two
        files can share a record, so the file's hash is checked as well."""
        def record(*parts):
            found = json.loads(read.ROOT.joinpath(*parts).read_text())
            return found.get('parity') or found['adapter']
        stage2 = ('state', 'evidence', 'stage2')
        swift = record(*stage2, 'swift-0.1', 'receipt.json')
        self.assertEqual(swift, record('swift', 'more', 'evidence', 'near1', 'checks.json'))
        self.assertEqual(record(*stage2, 'state-0.1', 'receipt.json'), record('state', 'evidence', 'near1', 'all', 'receipt.json'))
        rest = [record(*stage2, a, 'receipt.json') for a in ('stock-0.1', 'state-0.1', 'file-0.1')]
        rest.append(record('state', 'write', 'evidence', 'write1', 'k512b4', 'receipt.json'))
        self.assertEqual(len({r['cached'] for r in [swift, *rest]}), 5)

    def test_stock_s_nearby_run_must_be_the_locked_one(self):
        """Emptied answers with a receipt to match would make any file look harmless."""
        fake = self.root/'stock1'
        shutil.copytree(read.ROOT/'ceam'/'evidence'/'stock1', fake)
        for arm in ('near', 'near-think'):
            path, receipt = fake/arm/'answers.jsonl', fake/arm/'receipt.json'
            path.write_text(''.join(json.dumps(json.loads(x) | dict(answer='')) + '\n' for x in path.read_text().splitlines()))
            receipt.write_text(json.dumps(json.loads(receipt.read_text()) | dict(answers=digest(path))))
            with self.assertRaisesRegex(ValueError, 'lock mismatch .*stock1/near'):
                read.nearby(self.key, fake, 'unused', None)


if __name__ == '__main__':
    unittest.main()
