"""g1_verdict.py on made-up scores, and g1_read.sh with stand-ins for the programs that it starts. No model, no message of the test. usage: python3 test_g1_run.py"""
import contextlib
import io
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import tempfile
import time
import unittest

import g1_count
import g1_verdict as v
from read import sha

HERE = Path(__file__).resolve().parent
DESK = 'import json\ndef read(reply):\n    try: return json.loads(reply)\n    except ValueError: return None\ndef decide(f): return {"action": f["kind"]}\n'


def pairs(score, wrong):
    """The pairs won, counted one by one and doubled."""
    return sum(2*(a > b) + (a == b) for a, x in zip(score, wrong) if x for b, y in zip(score, wrong) if not y)


def rank(score):
    return [2*sum(b < a for b in score) + sum(b == a for b in score) + 1 for a in score]


class Verdict(unittest.TestCase):
    def test_against_counting_every_pair(self):
        rng, seen = random.Random(1), set()
        for _ in range(400):
            n = rng.randint(12, 32)
            wrong = [i < rng.choice((6, 8, 11)) or rng.random() < .2 for i in range(n)]
            rows = [{k: rng.randint(0, 9) + w*rng.randint(0, 4) for k in ('R1', 'R2', 'R3', 'R4', 'R5')} | {k: rng.randint(0, 9) + w*rng.randint(0, 9) for k in ('I1', 'I2')} for w in wrong]
            differs = [rng.random() < .5 for _ in wrong]
            out = v.rule(v.columns(rows, differs), wrong)
            if min(sum(wrong), n - sum(wrong)) < 6:
                self.assertEqual(out, dict(said='dead: too few'))
                continue
            col = lambda k: [r[k] for r in rows]
            r7 = [sum(x) for x in zip(*(rank(col(k)) for k in ('R1', 'R2', 'R3', 'R4', 'R5')))]
            inner = rank([a + b for a, b in zip(rank(col('I1')), rank(col('I2')))])
            new = pairs([a + b for a, b in zip(rank(r7), inner)], wrong)
            rivals = [pairs(col(k), wrong) for k in ('R1', 'R2', 'R3', 'R4', 'R5')] + [pairs([100*d + a for d, a in zip(differs, col('R1'))], wrong), pairs(r7, wrong)]
            all_ = 2*sum(wrong)*(n - sum(wrong))
            go = (new - max(rivals))*100 >= 3*all_
            seen.add(go)
            self.assertEqual((out['lead_in_pairs'], out['pairs'], out['said'].startswith('go on')), ((new - max(rivals))/2, all_/2, go))
        self.assertEqual(seen, {True, False})

    def test_the_margin_is_not_rounded(self):
        """10 wrong and 20 right make 200 pairs, so a lead of 6 is needed."""
        wrong = [True]*10 + [False]*20
        flat = {k: [0]*30 for k in v.RIVALS + ('I1', 'I2')}

        half = [21] + [20]*29  # one wrong answer ahead of all 20 right ones: 10 pairs more
        self.assertTrue(v.rule(flat | dict(New=half), wrong)['said'].startswith('go on'))

        def exact(lead):  # so many right answers below all the others
            return [20]*10 + [19]*lead + [20]*(20 - lead)
        self.assertEqual(pairs(exact(1), wrong), 200 + 10)  # one right answer below all: 5 pairs more, one short
        self.assertTrue(v.rule(flat | dict(New=exact(1)), wrong)['said'].startswith('closed'))
        self.assertTrue(v.rule(flat | dict(New=exact(2)), wrong)['said'].startswith('go on'))

    def test_the_whole_way(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            (root/'author').mkdir()
            (root/'author/desk.py').write_text(DESK)
            ids = [f'desk-{i:03}' for i in range(32)]
            (root/'key.json').write_text(json.dumps({i: dict(action='a') for i in ids}))
            (root/'MADE.sha256').write_text(f"{sha(root/'key.json')}  key.json\n{sha(root/'author/desk.py')}  author/desk.py\n")
            pins = []
            facts = dict.fromkeys(('days', 'channel', 'receipt', 'member', 'handoff', 'used', 'box', 'price')) | dict(kind='a')
            for run, arm, say in (('once', 'short_shown', lambda n: dict(action='b' if n % 2 else 'a')), ('once', 'facts', lambda n: facts), ('thinks', 'short_shown_thinks', lambda n: dict(action='b' if n < 10 else 'a')),
                                  ('thinks', 'rules_shown_thinks', lambda n: dict(action='b' if n < 12 else 'a'))):
                out = root/'step-1'/run/arm
                out.mkdir(parents=True)
                (out/'answers.jsonl').write_text(''.join(json.dumps(dict(id=i, answer=json.dumps(say(n)), ended=True, answer_tokens=5, prompt_tokens=9, think=dict(started=True, closed=n != 31, tokens=10 + n % 7))) + '\n' for n, i in enumerate(ids)))
                (out/'private.jsonl').write_text(''.join(json.dumps(dict(id=i, text='SECRET')) + '\n' for i in ids))
                pins.append(f"{sha(out/'answers.jsonl')}  step-1/{run}/{arm}\n")
            bar = root/'step-1/thinks/short_shown_thinks'
            row = lambda n: dict(id=ids[n], R1=10 + n % 7, R2=n % 5, R3=n % 3, R4=n % 4, R5=n % 6, I1=100*(n < 10) + n, I2=100*(n < 10) + n)

            def go(rows, publish=True, **other):
                scores = root/'scores.json'
                scores.write_text(json.dumps(dict(rows=rows, valid=True, answers=sha(bar/'answers.jsonl'), thoughts=sha(bar/'private.jsonl')) | other))
                (root/'hashes').write_text(''.join(pins) + (f'{sha(scores)}  step-1/g1/scores.json\n' if publish else ''))
                before, g1_count.HERE, shown = g1_count.HERE, root, io.StringIO()
                try:
                    with contextlib.redirect_stdout(shown):
                        out = v.main(root/'author', root/'key.json', root/'step-1/once', root/'step-1/thinks', root/'hashes', scores)
                finally:
                    g1_count.HERE = before
                self.assertFalse(any(x in shown.getvalue() for x in ('desk-', 'SECRET', 'action')))
                return out
            whole = [row(n) for n in range(31)]
            out = go(whole)
            self.assertEqual((out['bar'], out['finished'], out['wrong'], out['pairs'], out['auc']['I1']), ('short_shown_thinks', 31, 10, 210, 1.))
            self.assertTrue(out['said'].startswith('go on'))
            for bad in (dict(rows=whole[1:]), dict(rows=whole, publish=False), dict(rows=whole, valid=False), dict(rows=whole, answers='x')):
                with self.assertRaises(SystemExit):
                    go(**bad)


class Launcher(unittest.TestCase):
    """The stand-in for systemd-run starts the script itself, and the one for python3 does what the file `plan` says."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.bin = self.root/'bin'
        self.bin.mkdir()
        shutil.copy(HERE/'g1_read.sh', self.root)
        (self.root/'data').write_text('x')
        (self.root/'arm').mkdir()
        (self.root/'plan').write_text('exit 0')
        self.program('systemd-run', 'echo "$@" > unit\nwhile test "$1" != bash; do case $1 in --setenv=*) export "${1#--setenv=}";; esac; shift; done\nexec "$@"')
        self.program('python3', 'echo "$@" >> calls\n. ./plan')
        self.program('pgrep', 'test -e busy')
        self.program('timeout', 'shift; exec "$@"')
        self.memory(90)
        self.pin()

    def tearDown(self):
        self.tmp.cleanup()

    def program(self, name, does):
        (self.bin/name).write_text('#!/bin/bash\n' + does + '\n')
        (self.bin/name).chmod(0o755)

    def memory(self, gb):
        (self.root/'meminfo').write_text(f'MemAvailable: {gb*10**9//1024} kB\n')

    def pin(self):
        (self.root/'G1-PINS.sha256').write_text(f"{sha(self.root/'data')}  data\n")

    def run_it(self, *args, wait=True):
        env = os.environ | dict(PATH=f"{self.bin}:{os.environ['PATH']}", MODEL='/m', MEMINFO=str(self.root/'meminfo'), TICK='.05')
        job = subprocess.Popen(['bash', str(self.root/'g1_read.sh'), *args], cwd=self.root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        return (job.wait(20), job.stdout.read(), job.stdout.close())[:2] if wait else job

    def text(self, name):
        file = self.root/name
        return file.read_text() if file.exists() else ''

    def test_reads_and_reports(self):
        self.assertEqual(self.run_it('read', 'data', 'arm')[0], 0)
        self.assertEqual(self.text('scores.status'), '0\n')
        self.assertEqual(self.text('calls'), f"-Bu g1_read.py read scores.json {self.root}/data {self.root}/arm\n")
        self.assertIn('MemoryMax=40G', self.text('unit'))
        self.assertIn('[run-contract]', self.text('scores.log'))
        self.assertEqual(self.run_it('read', 'data', 'arm')[0], 8)  # never twice

    def test_practice_writes_and_then_reads(self):
        self.assertEqual(self.run_it('practice')[0], 0)
        self.assertEqual([x.split()[2] for x in self.text('calls').splitlines()], ['write', 'read'])
        self.assertEqual(self.text('practice.status'), '0\n')

    def test_a_failed_writing_is_not_read(self):
        (self.root/'plan').write_text('exit 3')
        self.assertEqual(self.run_it('practice')[0], 3)
        self.assertEqual((len(self.text('calls').splitlines()), self.text('practice.status')), (1, '3\n'))

    def test_refuses(self):
        (self.root/'busy').write_text('')
        self.assertEqual(self.run_it('read', 'data', 'arm')[0], 8)
        (self.root/'busy').unlink()
        self.memory(65)
        self.assertEqual(self.run_it('read', 'data', 'arm')[0], 8)
        self.memory(90)
        (self.root/'data').write_text('y')
        self.assertEqual(self.run_it('read', 'data', 'arm')[0], 9)
        self.assertEqual((self.text('calls'), self.text('unit'), self.text('scores.status')), ('', '', ''))

    def test_stops_when_memory_runs_out(self):
        (self.root/'plan').write_text('exec sleep 15')
        job = self.run_it('read', 'data', 'arm', wait=False)
        while not self.text('calls'):
            time.sleep(.05)
        self.memory(20)
        self.assertEqual(job.wait(10), 143)
        job.stdout.close()
        self.assertIn('stopped: under 30 GB', self.text('scores.log'))
        self.assertEqual(self.text('scores.status'), '143\n')

    def test_the_pattern_knows_a_training(self):
        """The real pgrep, with the pattern from the script."""
        pattern = next(x for x in (HERE/'g1_read.sh').read_text().splitlines() if 'pgrep -u' in x).split("-f '")[1].split("'")[0]
        for line, busy in (('python3 -Bu train.py data trained', True), ('python3 -Bu quick.py quick-sql requests.jsonl', True), ('/usr/bin/python3.12 -B g1_read.py read a b c', True), ('bash g1_read.sh practice', False), ('python3 -B g1_count.py a', False), ('vim train.py', False)):
            self.assertEqual(subprocess.run(['grep', '-Eq', pattern], input=line, text=True).returncode == 0, busy, line)


if __name__ == '__main__':
    unittest.main()
