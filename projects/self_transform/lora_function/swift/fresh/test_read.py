"""read.py on made-up runs: which runs replace rank 4, which do not, and which do not count. No real answer or key is read, except
in the last test, which replays rank 4's locked nearby run as if it were the file's when NEAR_KEY names the nearby key."""
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

import read

DEPTHS = (1, 2, 4, 6, 8, 10)
KEY = {f'q{s:02d}-{d}': dict(expected=str(d), depth=d, set=s) for s in range(20) for d in DEPTHS}
IDS = sorted(KEY)


def reply(i, steps, right=True):
    return dict(id=i, answer=KEY[i]['expected'] if right else 'x', ended=True, steps=steps,
                think=dict(started=steps > 5, closed=True, tokens=max(steps - 5, 0)))


def arm(folder, name, steps, wrong=(), serve=None, switch=0, adapter=None, moved=None, weights='w0'):
    out = Path(folder)/name
    out.mkdir(parents=True)
    rows = [reply(i, steps(i) if callable(steps) else steps, i not in wrong) for i in IDS]
    (out/'answers.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
    total = sum(r['steps'] for r in rows)
    (out/'receipt.json').write_text(json.dumps(dict(
        serve_ns=serve if serve is not None else total * 10**6, switch_ns=switch, adapter=adapter, weights_moved=moved, weights=weights,
        orders=[[]] * 10)))


class Read(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.first, self.second = self.root/'one', self.root/'two'
        arm(self.first, 'stock-0', 2, wrong=IDS[:110])
        arm(self.first, 'stock-0.1', 400)
        arm(self.first, 'stock-0.2', 420)

    def tearDown(self):
        shutil.rmtree(self.root)

    def run_with(self, swift=300, file=310, file_wrong=(), swift_wrong=(), file_serve=None, stock=400, brief=380, half=390,
                 brief_wrong=IDS[:10], half_wrong=IDS[:10], weights='w0'):
        arm(self.second, 'stock-0.1', stock)
        arm(self.second, 'swift-0.1', swift, wrong=swift_wrong, adapter=read.SWIFT)
        arm(self.second, 'file-0.1', file, wrong=file_wrong, serve=file_serve, switch=10**9, adapter=read.FILE,
            moved=dict(moved=5, off_grid=1), weights=weights)
        arm(self.second, 'stock-brief', brief, wrong=brief_wrong)
        arm(self.second, 'stock-0.05', half, wrong=half_wrong)
        return read.read(KEY, self.first, self.second)

    def test_a_copy_of_rank_4_holds_every_check_and_waits_for_nearby(self):
        out = self.run_with(file=300)
        self.assertTrue(out['valid'] and out['swift']['useful'])
        self.assertEqual({k for k, v in out['checks'].items() if not v}, {'nearby'})
        self.assertIsNone(out['checks']['nearby'])
        self.assertIsNone(out['replaces'])
        self.assertEqual(out['file']['share_of_saving'], 1)
        self.assertEqual(out['best_choice'], 'swift-0.1')

    def test_a_copy_of_stock_saves_nothing(self):
        out = self.run_with(file=400)
        self.assertFalse(out['checks']['fewer_steps'] or out['checks']['keeps'])
        self.assertFalse(out['replaces'])

    def test_rank_4_saving_nothing_blocks_the_replacement(self):
        out = self.run_with(swift=400, file=300)
        self.assertFalse(out['swift']['useful'])
        self.assertFalse(out['replaces'])

    def test_fewer_right_than_rank_4(self):
        out = self.run_with(file=300, file_wrong=IDS[:1])
        self.assertTrue(out['checks']['close'])
        self.assertFalse(out['checks']['as_right'])
        self.assertFalse(out['replaces'])

    def test_four_net_losses_to_stock(self):
        self.assertFalse(self.run_with(file=300, file_wrong=IDS[:4], swift_wrong=IDS[:4])['checks']['close'])

    def test_less_than_three_quarters_of_the_saving(self):
        out = self.run_with(file=330)
        self.assertTrue(out['checks']['fewer_steps'])
        self.assertFalse(out['checks']['keeps'])

    def test_seconds_count_the_switch(self):
        self.assertFalse(self.run_with(file=300, file_serve=400 * 120 * 10**6)['checks']['fewer_seconds'])

    def test_a_different_start_hash_fails_undo(self):
        self.assertFalse(self.run_with(file=300, weights='w1')['checks']['undo'])

    def test_a_cheaper_close_rival_is_named(self):
        out = self.run_with(file=300, half=200, half_wrong=())
        self.assertEqual(out['best_choice'], 'stock-0.05')
        self.assertIsNone(out['replaces'])

    def test_a_changed_replay_does_not_count(self):
        out = self.run_with(file=300, stock=401)
        self.assertFalse(out['valid'])
        self.assertIsNone(out['replaces'])

    def test_stage_1_must_have_earned_stage_2(self):
        shutil.rmtree(self.first/'stock-0')
        arm(self.first, 'stock-0', 2)
        with self.assertRaises(ValueError):
            self.run_with()

    @unittest.skipUnless(os.environ.get('NEAR_KEY'), 'NEAR_KEY names the nearby key')
    def test_rank_4_s_nearby_run_read_as_the_file_s(self):
        ceam, near1 = read.ROOT/'ceam'/'evidence'/'stock1', read.ROOT/'swift'/'more'/'evidence'/'near1'
        copy = self.root/'near'
        shutil.copytree(near1, copy)
        for arm_name in ('near-111', 'near-think-111'):
            path = copy/arm_name/'receipt.json'
            path.write_text(json.dumps(json.loads(path.read_text()) | dict(adapter=read.FILE)))
        out = read.nearby(os.environ['NEAR_KEY'], ceam, copy)
        self.assertTrue(out['counts'] and out['holds'])
        self.assertEqual((out['near']['gained'], out['near']['lost'], out['near-think']['gained'], out['near-think']['lost']), (11, 2, 0, 0))
        out = read.nearby(os.environ['NEAR_KEY'], ceam, near1)
        self.assertFalse(out['counts'])


if __name__ == '__main__':
    unittest.main()
