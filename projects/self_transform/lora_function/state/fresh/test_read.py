"""read.py on made-up runs: what makes the file G4's replacement and what does not. No real answer or key of this draw is read. The last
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
SAME = dict(data='', prompts='p', weights='w', model='m', tokenizer='t', worker='s', bins='b', orders=[[]] * 10, lanes=12, threads=6, window=1152,
            answer_cap=64, count=120, decoder=read.read_screen.DECODER)


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


class Read(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.key, self.draw = self.root/'key.json', self.root/'draw.json'
        self.key.write_text(json.dumps(KEY))
        self.draw.write_text(json.dumps(dict(requests='r', key=digest(self.key))))

    def arm(self, folder, name, steps, wrong=(), seconds=None, **more):
        out = self.root/folder/name
        out.mkdir(parents=True)
        (out/'answers.jsonl').write_text(''.join(json.dumps(dict(
            id=i, answer='x' if i in wrong else KEY[i]['expected'], ended=True, steps=steps + KEY[i]['depth'],
            think=dict(started=True, closed=True, tokens=steps))) + '\n' for i in IDS))
        receipt = {**SAME, 'data': 'r', 'arm': name, 'adapter': None, 'level': '0.1', 'added': '', 'weights_moved': None, 'switch_ns': 0,
                   'steps': steps * 120 + sum(k['depth'] for k in KEY.values()), 'serve_ns': (seconds or steps) * 10**9, 'answers': digest(out/'answers.jsonl'), **more}
        (out/'receipt.json').write_text(json.dumps(receipt))
        return digest(out/'receipt.json')

    def go(self, file=210, file_wrong=(), state=200, state_wrong=(), stock_wrong=(), brief=380, brief_wrong=(), half=390, half_wrong=(), near=True,
           stage2=True, sha=read.FILE_SHA, seconds=None, half_level='0.05'):
        arms = {read.STOCK: self.arm('screen', read.STOCK, 400, stock_wrong), read.STATE: self.arm('screen', read.STATE, state, state_wrong, adapter=read.TEACHER_SHA),
                read.FILE: self.arm('screen', read.FILE, file, file_wrong, seconds, adapter=sha, switch_ns=10**10, weights_moved=dict(moved=5, off_grid=1))}
        (self.root/'screen'/'screen.json').write_text(json.dumps(dict(status='sealed', reason=None, skipped=dict.fromkeys(arms, 0), count=120, max_losses=3, arms=arms)))
        self.arm('rivals', 'stock-brief', brief, brief_wrong, added=read.RIVALS['stock-brief'][1])
        self.arm('rivals', 'stock-0.05', half, half_wrong, level=half_level)
        with patch.object(read, 'nearby', lambda *x: dict(counts=near is not None, holds=bool(near))):
            return read.read(self.key, self.root/'screen', digest(self.root/'screen'/'screen.json'), (self.root/'rivals', 'k', 's', 'f') if stage2 else (), self.draw)

    def test_all_six_hold(self):
        out = self.go()
        self.assertTrue(out['g4'])
        self.assertAlmostEqual(out['stage1']['file']['share_of_saving'], .95)
        self.assertEqual(out['stage1']['file']['gap_to_teacher']['steps'], 1200)
        # 190 s saved with 10 s of switching counted, so 200/120 s a question against 1 s a batch of switching.
        self.assertEqual(out['stage1']['file']['repays_after_questions'], .6)

    def test_stage_1_alone_leaves_g4_open(self):
        out = self.go(stage2=False)
        self.assertEqual(out['checks'], {'stage 1': True, 'beats rivals': None, 'nearby': None})
        self.assertIsNone(out['g4'])

    def test_one_fewer_right_than_the_teacher_ends_it(self):
        self.assertFalse(self.go(file_wrong=IDS[:1], stock_wrong=IDS[:1], stage2=False)['g4'])

    def test_one_fewer_right_than_stock_ends_it(self):
        self.assertFalse(self.go(file_wrong=IDS[:1], state_wrong=IDS[:1], stage2=False)['g4'])

    def test_slower_than_stock_ends_it(self):
        self.assertFalse(self.go(seconds=401, stage2=False)['g4'])

    def test_stage_2_is_not_read_after_a_stop(self):
        with self.assertRaisesRegex(ValueError, 'did not earn'):
            self.go(file_wrong=IDS[:1])

    def test_a_close_cheaper_rival_blocks(self):
        out = self.go(half=150, half_wrong=IDS[:3])
        self.assertTrue(out['rivals']['stock-0.05']['close'])
        self.assertFalse(out['checks']['beats rivals'] or out['g4'])

    def test_a_cheaper_rival_that_is_not_close_does_not_block(self):
        out = self.go(half=150, half_wrong=IDS[:4])
        self.assertFalse(out['rivals']['stock-0.05']['close'])
        self.assertTrue(out['g4'])

    def test_nearby_losses_block(self):
        self.assertFalse(self.go(near=False)['g4'])

    def test_a_nearby_run_that_does_not_count_is_refused(self):
        with self.assertRaisesRegex(ValueError, 'does not count'):
            self.go(near=None)

    def test_other_weights_or_a_wrong_rival_are_refused(self):
        with self.assertRaisesRegex(ValueError, 'other weights'):
            self.go(sha='other')
        shutil.rmtree(self.root/'screen')
        shutil.rmtree(self.root/'rivals')
        with self.assertRaisesRegex(ValueError, 'invalid rival'):
            self.go(half_level='0.1')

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
        out = read.nearby(os.environ['NEAR_KEY'], stock, copy)
        self.assertTrue(out['counts'] and out['holds'])
        self.assertFalse(read.nearby(os.environ['NEAR_KEY'], stock, near1)['counts'])


if __name__ == '__main__':
    unittest.main()
