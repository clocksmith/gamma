"""The reader against a second way of working out each number on a stand-in model with random weights, and the rule against slow counts and planted faults.
No checkpoint, no stored thought and no key is used. usage: python3 test_closed.py      needs torch, numpy, tokenizers and a C compiler
"""
import argparse
import contextlib
from hashlib import sha256
import io
import json
import math
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent/'house_rules')]
import power
import rule
import test_g1_read as stand

stand.FROM |= {'brief.py': 'brief', 'simple.py': 'lora_function/swift/more', 'read_cut.py': 'closed_thoughts'}
OPTIONS = ['red', 'lime', 'blue', 'gold']  # the stand-in tokenizer takes one token a letter, so they differ in the first


class Reader(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = type('Home', (stand.Read,), {})
        cls.home.setUpClass()
        import read_cut
        cls.r, cls.g, cls.torch, cls.model, cls.root = read_cut, cls.home.g, cls.home.torch, cls.home.model, cls.home.root
        read_cut.TOKENIZER = read_cut.brief.TOKENIZER = cls.g.TOKENIZER
        read_cut.CUT = 2
        room = read_cut.brief.check
        read_cut.brief.check = lambda ok, why: None if why.startswith('prompt length') else room(ok, why)  # the stand-in tokenizer takes one token a letter

    @classmethod
    def tearDownClass(cls):
        cls.home.tearDownClass()

    def run_of(self, name, lengths=(130, 100, 40), choice=None, spoil=lambda files: None):
        """A stored run in the published form, whose choices are those of the stand-in model unless given."""
        r, folder = self.r, self.root/name
        (folder/'stock').mkdir(parents=True)
        (folder/'rivals').mkdir()
        rng = random.Random(1)
        asked = [dict(id=f'a{n:02d}-x-001', options=OPTIONS, rule='Pick the color.', item=f'a hat, {n}') for n in range(len(lengths))]
        (folder/'requests.jsonl').write_text(''.join(json.dumps(x) + '\n' for x in asked))
        words = [''.join(rng.choice('abc defg') for _ in range(n)) for n in lengths]
        (folder/'private.jsonl').write_text(''.join(json.dumps(dict(id=x['id'], text=w)) + '\n' for x, w in zip(asked, words)))
        text = self.g.Text(self.root/'model')
        files = {'stock/calls.jsonl': [], **{f'rivals/cap-{c}.jsonl': [] for c in (60, 80, 100)}}
        for n, (p, w) in enumerate(zip(r.brief.prepare(text.tok, asked, 'full'), words)):
            ids = text.code(w)
            files['stock/calls.jsonl'].append(dict(id=p['id'], prompt_sha=p['prompt_sha'], think=dict(tokens=len(ids), sha=r.simple.digest(ids)), scores=[9.]*4, choice=3))
            for c in (60, 80, 100):
                pick = self.plain(p, ids[:c], text)[0] if choice is None else choice
                files[f'rivals/cap-{c}.jsonl'].append(dict(id=p['id'], thought_tokens=len(ids[:c]), sha=r.simple.digest(ids[:c]), choice=pick if c == 100 else (pick + (c == 60)*(n % 2)) % 4))
        spoil(files)
        for k, rows in files.items():
            (folder/k).write_text(''.join(json.dumps(x) + '\n' for x in rows))
        (folder/'receipt.json').write_text(json.dumps(dict(model=self.home.cpu.PIN, tokenizer=r.TOKENIZER, data=r.sha(folder/'requests.jsonl'), files={k: r.sha(folder/k) for k in files})))
        return folder

    def read(self, folder, count=False, same=0.):
        shown, out, before = io.StringIO(), folder/f'{count}-{same}.json', self.r.SAME
        self.r.SAME = same
        try:
            with contextlib.redirect_stdout(shown), self.torch.inference_mode():
                self.r.read(argparse.Namespace(output=out, requests=folder/'requests.jsonl', stored=folder, thoughts=folder/'private.jsonl', count=count))
        finally:
            self.r.SAME = before
            self.assertNotRegex(shown.getvalue(), r'a0\d|hat|color')
        return json.loads(out.read_text()) if out.exists() else None, shown.getvalue()

    def plain(self, p, thought, text, extra=()):
        """The choice, the states and the early states of prompt, thought, marks and answer stem, read through long.py's cache."""
        torch, d, model = self.torch, self.model.d, self.model
        marks = [text.tok.token_to_id(x) for x in ('<|content_thinking|>', '<|end_message|>', '<|message_model|>', '<|content_text|>')]
        ids = [*p['start'], marks[0], *thought, *marks[1:], *text.code('Answer:')]
        ids += [text.code(' red')[0]]  # every option begins with a space, and then differs
        at = len(ids) - 1
        ids += list(extra)
        seen, block = [], model.block
        model.block = lambda i, *a: seen.append((i, block(i, *a))) or seen[-1][1]
        self.home.leads.clear()
        cache = self.g.long.Long(1, len(ids))
        cache.prefill(0, len(ids))
        try:
            with torch.inference_mode():
                h = model.read(ids, cache)
        finally:
            del model.block
        early = [x for i, x in seen if i == 17][1]
        early = early/(early**2).mean(-1, keepdim=True).add(1e-6).sqrt()*d['model.norm.weight']
        say = lambda x: 30*torch.tanh(x @ d['lm_head.weight'].T/30)
        first = [text.code(x[0])[0] for x in OPTIONS]
        options, before = say(h[at])[first], say(early[at])[first]
        return int(options.argmax()), options.tolist(), before.tolist(), ids, h, early, say, torch.stack([x[:, 0] - x[:, 1] for x in self.home.leads])

    def test_numbers_against_a_plain_reading(self):
        folder, r = self.run_of('good'), self.r
        got, shown = self.read(folder)
        self.assertIn('stored choices recovered 3 of 3', shown)
        self.assertIn('3 answers, 2 cut', shown)  # the runner stops at 100 tokens, so one of exactly 100 counts as cut
        text, (early60, late, calls) = self.g.Text(self.root/'model'), (self.g.lines(folder/f'rivals/cap-{c}.jsonl') for c in (60, 80, 100))
        self.assertGreater(len({(a['choice'] == b['choice'], b['choice'] == c['choice']) for a, b, c in zip(early60, late, calls)}), 1)
        prompts = r.brief.prepare(text.tok, r.inputs(folder/'requests.jsonl'), 'full')
        for n, (row, p, w) in enumerate(zip(got['rows'], prompts, self.g.lines(folder/'private.jsonl'))):
            thought, choice = text.code(w['text'])[:100], calls[n]['choice']
            question = text.code('<|content_model_end_sampling|><|message_user|><|content_text|>' + r.ASK + '<|end_message|><|message_model|><|content_text|>')
            _, options, before, ids, h, early, say, leads = self.plain(p, thought, text, [*text.code(OPTIONS[choice]), text.tok.token_to_id('<|end_message|>'), *question])
            t, end = len(p['start']) + 1, text.tok.token_to_id('<|end_message|>')
            places = range(t, t + len(thought))
            logp, then = ([float(say(x[k - 1]).log_softmax(0)[ids[k]]) for k in places] for x in (h, early))
            mean = lambda x: sum(x)/len(x)
            share = [math.exp(o)/sum(map(math.exp, options)) for o in options]
            ahead = lambda s: s[choice] - max(v for k, v in enumerate(s) if k != choice)
            last = say(h[t + len(thought) - 1]).tolist()
            votes = say(h[-1])
            want = dict(choice=choice, request=len(p['start']), length=len(thought), cut=int(n < 2), changed80=int(late[n]['choice'] != choice), changes=int(late[n]['choice'] != choice) + int(early60[n]['choice'] != late[n]['choice']), margin=-ahead(options), entropy=-sum(q*math.log(q) for q in share),
                        closing=max(v for k, v in enumerate(last) if k != end) - last[end], thought_logp=-mean(logp), asked=float(votes[text.code('No')[0]] - votes[text.code('Yes')[0]]),
                        pass2_thought=mean(logp) - mean(then), experts=-mean([float(leads[:, k - 1].min()) for k in places]), pass2_choice=-ahead(before))
            self.assertEqual(set(row) - {'id'}, set(want))
            for k, v in want.items():
                self.assertAlmostEqual(row[k], v, delta=3e-3, msg=f'{k} of answer {n}')

    def test_nothing_after_the_limit_counts(self):
        """Another thought after token 100, or none, another length and other stock scores change no number."""
        one = self.run_of('one')
        want = self.read(one)[0]['rows']
        for name, tail in (('two', 'zzz zz'), ('three', '')):
            self.assertEqual(self.read(self.altered(one, name, tail))[0]['rows'], want)

    def altered(self, one, name, tail):
        two = self.root/name
        shutil.copytree(one, two, ignore=shutil.ignore_patterns('False*'))
        rows, calls = self.g.lines(two/'private.jsonl'), self.g.lines(two/'stock/calls.jsonl')
        rows[0]['text'] = rows[0]['text'][:100] + tail
        ids = self.g.Text(self.root/'model').code(rows[0]['text'])
        calls[0].update(think=dict(tokens=len(ids), sha=self.r.simple.digest(ids)), scores=[0.]*4, choice=0)
        (two/'private.jsonl').write_text(''.join(json.dumps(x) + '\n' for x in rows))
        (two/'stock/calls.jsonl').write_text(''.join(json.dumps(x) + '\n' for x in calls))
        receipt = json.loads((two/'receipt.json').read_text())
        receipt['files']['stock/calls.jsonl'] = self.r.sha(two/'stock/calls.jsonl')
        (two/'receipt.json').write_text(json.dumps(receipt))
        return two

    def test_refusals(self):
        with self.assertRaisesRegex(ValueError, 'void'):  # stored choices that the replay doesn't give back
            self.read(self.run_of('other', choice=2 if self.g.lines(self.run_of('probe')/'rivals/cap-100.jsonl')[0]['choice'] != 2 else 1))
        self.assertFalse(json.loads((self.root/'other/False-0.0.json').read_text())['valid'])
        with self.assertRaisesRegex(ValueError, 'void'):  # random weights choose other thought tokens
            self.read(self.run_of('again'), same=.98)
        with self.assertRaisesRegex(ValueError, '1 of 3 thoughts encode otherwise'):
            self.read(self.run_of('sha', choice=0, spoil=lambda f: f['stock/calls.jsonl'][1]['think'].update(sha='x')), True)
        with self.assertRaisesRegex(ValueError, '1 of 3 thoughts encode otherwise'):
            self.read(self.run_of('capsha', choice=0, spoil=lambda f: f['rivals/cap-100.jsonl'][2].update(sha='x')), True)
        with self.assertRaisesRegex(ValueError, 'another prompt'):
            self.read(self.run_of('prompt', choice=0, spoil=lambda f: f['stock/calls.jsonl'][0].update(prompt_sha='x')), True)
        folder = self.run_of('file', choice=0)
        with (folder/'rivals/cap-80.jsonl').open('a') as f:
            f.write('\n')
        with self.assertRaisesRegex(ValueError, 'not the published one'):
            self.read(folder, True)
        with self.assertRaisesRegex(ValueError, 'not the 2 cut thoughts'):
            self.read(self.run_of('count', lengths=(130, 99, 40), choice=0), True)
        before, self.r.RATE = self.r.RATE, 100
        try:
            with self.assertRaisesRegex(ValueError, 'longer than the plan allows'):
                self.read(self.run_of('slow', choice=0), True)
        finally:
            self.r.RATE = before


def slow_caught(doubt, wrong, budget):
    """The average over many orders of equal doubts."""
    rng, total = random.Random(1), 0
    for _ in range(400):
        order = sorted(range(len(doubt)), key=lambda i: (-doubt[i], rng.random()))
        total += sum(bool(wrong[i]) for i in order[:budget])
    return total/400


def made(seed, gain=2.):
    return power.draw(np.random.default_rng(seed), .6, gain, 0)[:4]


class Rule(unittest.TestCase):
    def test_counting(self):
        rng = np.random.default_rng(3)
        for _ in range(6):
            doubt, wrong, makers = rng.integers(0, 9, 60).astype(float), rng.random(60) < .3, np.arange(60) % 7
            self.assertAlmostEqual(rule.caught(doubt, wrong, 15), slow_caught(doubt, wrong, 15), delta=.35)
            both = [(a, b) for a in range(60) for b in range(60) if wrong[a] and not wrong[b]]
            score = lambda ab: (doubt[ab[0]] > doubt[ab[1]]) + (doubt[ab[0]] == doubt[ab[1]])/2
            self.assertAlmostEqual(rule.auc(doubt, wrong), sum(map(score, both))/len(both))
            same = [p for p in both if makers[p[0]] == makers[p[1]]]
            self.assertAlmostEqual(rule.auc(doubt, wrong, makers), sum(map(score, same))/len(same))
            self.assertEqual(rule.ranks(doubt).tolist(), [sum(b < a for b in doubt) + (sum(b == a for b in doubt) - 1)/2 for a in doubt])

    def test_a_fit_never_sees_the_maker(self):
        x, score, wrong, makers = made(1)
        out = rule.held_out(x, wrong, makers)
        for m in (0, 17, 39):
            other = wrong.copy()
            other[makers == m] = ~other[makers == m]
            self.assertTrue(np.allclose(rule.held_out(x, other, makers)[makers == m], out[makers == m]))
        self.assertTrue(np.allclose(rule.held_out(x, wrong, makers, x, makers), out))

    def test_the_fit_is_at_its_best(self):
        x, _, wrong, _ = made(2)
        x, y = (x - x.mean(0))/x.std(0), wrong.astype(float)
        w = rule.fit(x, y)

        def cost(w):
            z = w[0] + x @ w[1:]
            return np.logaddexp(0, z).sum() - y @ z + rule.RIDGE*(w[1:]**2).sum()/2
        for k in range(len(w)):
            for step in (-.01, .01):
                self.assertLess(cost(w), cost(w + step*np.eye(len(w))[k]))

    def test_each_condition_can_stop_it(self):
        wrong, makers = np.zeros(240, bool), np.arange(240) % 40
        wrong[:62] = True
        ordinary = np.where(np.arange(240) < 25, 2., np.where((np.arange(240) >= 62) & (np.arange(240) < 97), 1.5, 0.))  # catches 25 of 62 in 60
        better = lambda n: np.where(np.arange(240) < n, 2., np.where((np.arange(240) >= 62) & (np.arange(240) < 122 - n), 1.5, 0.))
        judge = lambda new, **k: rule.judge(new, [ordinary], ordinary, wrong, makers, **k)
        self.assertEqual([(judge(better(n), least=8)['lead'], judge(better(n), least=8)['passes']) for n in (33, 32)], [(8, True), (7, False)])
        self.assertEqual([(judge(better(n), inside=-1)['lead'], judge(better(n), inside=-1)['passes']) for n in (33, 25)], [(8, True), (0, False)])
        self.assertFalse(judge(better(33), inside=.9)['passes'])
        # one maker holds the eight extra catches
        many = np.where((np.arange(240) >= 25) & (np.arange(240) < 33), 0, makers + 1)
        new = np.where(np.arange(240) < 33, 2., np.where((np.arange(240) >= 62) & (np.arange(240) < 97), 1.5, 0.))
        r = rule.judge(new, [ordinary], ordinary, wrong, many, inside=-1)
        self.assertEqual((r['lead'], r['passes']), (8, False))
        self.assertLessEqual(r['least_without_a_maker'], 0)

    def test_from_files_to_a_verdict(self):
        with tempfile.TemporaryDirectory() as folder:
            at = lambda n: Path(folder)/n
            for seed, gain, said in ((5, 6., 'pass'), (5, 0, 'stop')):
                x, score, wrong, makers = made(seed, gain)
                cut = np.arange(240) < 211
                rows = [dict(id=f'm{m:02d}-s-{n:03d}', choice=n % 4, **dict(zip(rule.ORDINARY, map(float, [*x[n], 0, 0]))), **dict(zip(rule.INNER, map(float, (score[n], score[n], x[n, 7]))))) for n, m in enumerate(makers)]
                for n, r in enumerate(rows):
                    r['cut'] = int(cut[n])
                at('requests').write_text(''.join(json.dumps(dict(id=r['id'], options=OPTIONS)) + '\n' for r in rows))
                at('key').write_text(json.dumps({r['id']: OPTIONS[(r['choice'] + int(w)) % 4] for r, w in zip(rows, wrong)}))

                def decided(**other):
                    at('scores').write_text(json.dumps(dict(rows=rows, valid=True, limit=100) | other))
                    shown = io.StringIO()
                    with contextlib.redirect_stdout(shown):
                        rule.decide(at('scores'), at('requests'), at('key'))
                    return shown.getvalue()
                shown = decided()
                self.assertIn('\n' + said, shown)
                self.assertNotRegex(shown, r'm\d\d-')
                for name, d in (('only the two of the thought', score), ('only the one of the choice', x[:, 7])):
                    self.assertIn(f'\n{name} | {rule.caught(d, wrong, 60):.1f} | {rule.auc(d, wrong):.3f} | ', shown)
                for other in (dict(valid=False), dict(limit=80), dict(rows=rows[1:])):
                    with self.assertRaises(SystemExit):
                        decided(**other)
                rows[0]['cut'] = 0
                with self.assertRaisesRegex(SystemExit, '210 cut'):
                    decided()

    def test_the_names_are_the_readers(self):
        text = (HERE/'read_cut.py').read_text()
        for names in (rule.ORDINARY, rule.INNER):
            self.assertIn(', '.join(map(repr, names)) + '\n', text)


class Start(unittest.TestCase):
    """read_cut.sh with stand-ins for the programs that it starts. The one for systemd-run starts the script itself, and the one for python3 does what the file `plan` says."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root, self.args = Path(self.tmp.name).resolve(), ('read', 'replay', 'asked', 'stored', 'thoughts')
        for d in ('bin', 'stored'):
            (self.root/d).mkdir()
        shutil.copy(HERE/'read_cut.sh', self.root)
        for f in ('data', 'asked', 'stored/receipt.json', 'thoughts'):
            (self.root/f).write_text('x')
        (self.root/'plan').write_text('exit 0')
        for name, does in {'systemd-run': 'echo "$@" > unit\nwhile test "$1" != bash; do case $1 in --setenv=*) export "${1#--setenv=}";; esac; shift; done\nexec "$@"',
                           'python3': 'echo "$@" >> calls\n. ./plan', 'pgrep': 'test -e busy', 'timeout': 'shift; exec "$@"'}.items():
            (self.root/'bin'/name).write_text('#!/bin/bash\n' + does + '\n')
            (self.root/'bin'/name).chmod(0o755)
        self.memory(90)
        (self.root/'CLOSED-PINS.sha256').write_text(sha256(b'x').hexdigest() + '  data\n')

    def tearDown(self):
        self.tmp.cleanup()

    def memory(self, gb):
        (self.root/'meminfo').write_text(f'MemAvailable: {gb*10**9//1024} kB\n')

    def start(self, *args):
        env = os.environ | dict(PATH=f"{self.root/'bin'}:{os.environ['PATH']}", MODEL='/m', MEMINFO=str(self.root/'meminfo'), TICK='.05')
        return subprocess.Popen(['bash', str(self.root/'read_cut.sh'), *(args or self.args)], cwd=self.root, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def text(self, name):
        file = self.root/name
        return file.read_text() if file.exists() else ''

    def test_reads_once_and_reports(self):
        self.assertEqual(self.start().wait(20), 0)
        r = self.root
        self.assertEqual((self.text('replay.status'), self.text('calls')), ('0\n', f'-Bu read_cut.py replay.json {r}/asked {r}/stored {r}/thoughts\n'))
        self.assertIn('MemoryMax=40G', self.text('unit'))
        self.assertIn(f'[run-contract] run_name=tri1-closed-replay pairs_input_spec={r}/asked ', self.text('replay.log'))
        self.assertEqual(self.start().wait(20), 8)

    def test_a_failure_is_reported(self):
        (self.root/'plan').write_text('exit 3')
        self.assertEqual((self.start().wait(20), self.text('replay.status')), (3, '3\n'))

    def test_count_starts_no_unit(self):
        self.assertEqual(self.start('count', 'asked', 'stored', 'thoughts').wait(20), 0)
        self.assertEqual((self.text('calls'), self.text('unit')), ('-B read_cut.py none.json asked stored thoughts --count\n', ''))

    def test_refuses(self):
        for args in ((), ('read', '../x', 'asked', 'stored', 'thoughts'), ('read', 'replay', 'asked', 'stored')):
            if args:
                self.assertEqual(self.start(*args).wait(20), 2)
        (self.root/'busy').write_text('')
        self.assertEqual(self.start().wait(20), 8)
        (self.root/'busy').unlink()
        self.memory(65)
        self.assertEqual(self.start().wait(20), 8)
        self.memory(90)
        (self.root/'replay.json').write_text('old')
        self.assertEqual(self.start().wait(20), 8)
        (self.root/'replay.json').unlink()
        (self.root/'data').write_text('y')
        self.assertEqual(self.start().wait(20), 9)
        self.assertEqual((self.text('calls'), self.text('unit'), self.text('replay.status')), ('', '', ''))

    def test_stops_when_memory_runs_out(self):
        (self.root/'plan').write_text('exec sleep 15')
        job = self.start()
        while not self.text('calls'):
            time.sleep(.05)
        self.memory(20)
        self.assertEqual((job.wait(10), self.text('replay.status')), (143, '143\n'))
        self.assertIn('stopped: under 30 GB', self.text('replay.log'))

    def test_the_real_pgrep_pattern(self):
        pattern = next(x for x in (HERE/'read_cut.sh').read_text().splitlines() if 'pgrep -u' in x).split("-f '")[1].split("'")[0]
        for line, busy in (('python3 -Bu change.py out q once', True), ('python3 -Bu read_cut.py a b c d', True), ('/usr/bin/python3.12 -B quick.py x', True), ('bash read_cut.sh read a', False), ('vim change.py', False)):
            self.assertEqual(subprocess.run(['grep', '-Eq', pattern], input=line, text=True).returncode == 0, busy, line)

    def test_the_pins(self):
        pins = dict(reversed(x.split()) for x in (HERE/'CLOSED-PINS.sha256').read_text().splitlines())
        for name, where in {**stand.FROM, 'read_cut.sh': 'closed_thoughts'}.items():
            self.assertEqual(pins.get(name), sha256((HERE.parent/where/name).read_bytes()).hexdigest(), name)


class Page(unittest.TestCase):
    def test_the_numbers_of_the_page(self):
        page, sums = ((HERE/n).read_text() for n in ('PLAN.md', 'power.txt'))
        replay, fresh = ({r[0]: r[1:] for r in (x.split(' | ') for x in part.splitlines()) if r[0].startswith('ordinary')} for part in sums.split('\nfresh draws'))
        found = re.findall(r'^\| ([^|]+), (weaker|stronger) \| (\.\d+), (\.\d+) \| ([\d.]+%) \| ([\d.]+%) \| ([\d.]+%) \|$', page, re.M)
        self.assertEqual(len(found), 11)
        for world, side, old, new, one, four, eight in found:
            row = replay[f"ordinary {dict(weaker='0.6', stronger='1.2')[side]}, {world.lower()}"]
            self.assertEqual((row[0][1:], row[1][1:], row[-8], row[-5], row[-1]), (old, new, one, four, eight))
        rate = lambda rows, column, *names: [float(r[column][:-1]) for k, r in rows.items() if k.split(', ', 1)[1] in names]
        span = lambda *a: f'{min(rate(*a)):.0f} to {max(rate(*a)):.0f}'
        empty = 'no gain', 'maker alone', 'maker alone, strongly', 'maker and shared', 'maker and shared, strongly'
        self.assertEqual(len(rate(replay, -8, *empty)), 15)
        self.assertLessEqual(max(rate(replay, -8, *empty)), 5)
        self.assertIn(f"in at most {max(rate(replay, -8, *empty))}% of runs", page)
        alone, shared = empty[1:3], empty[3:]
        self.assertIn(f"leads by 8 in up to {max(rate(replay, -9, *alone)):.0f} of 100 runs, and passes all three conditions in at most {max(rate(replay, -8, *alone))} at a lead of 1", page)
        self.assertIn(f"leads by 8 in up to {max(rate(replay, -9, *shared)):.0f}, and passes in at most {max(rate(replay, -8, *shared))}", page)
        self.assertIn(f"some gain passes {span(replay, -8, 'some gain')} times in 100, more gain {span(replay, -8, 'more gain')}, and much gain {span(replay, -8, 'much gain')}", page)
        self.assertIn(f"pass at most {max(rate(fresh, -1, *empty))}% of the time, some gain {span(fresh, -1, 'some gain')}%, more gain {span(fresh, -1, 'more gain')}%", page)
        self.assertEqual((rule.BUDGET, rule.LEAD, rule.INSIDE, rule.WRONG, rule.CUT, power.FRESH, power.REVIEWS, power.AHEAD), (60, 1, .05, 62, 211, 400, 100, 6))
        self.assertEqual(round((58000*.0471 + 150)/60), 48)


if __name__ == '__main__':
    unittest.main()
