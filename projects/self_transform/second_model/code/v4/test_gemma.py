"""No model, no real answer and no other machine. usage: python3 -B -m unittest test_gemma

A stand-in for Ollama answers over HTTP and can misbehave in every way that the worker has to notice. It uses the made-up folders of version 3's tests.
"""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

import numpy as np
from sklearn.metrics import roc_auc_score

HERE = Path(__file__).resolve().parent
V3 = HERE.parent/'v3'
sys.path[:0] = [str(HERE), str(V3)]
import test_twice as old  # noqa: E402  (also names G1's folders)
import build2  # noqa: E402
import gemma  # noqa: E402
import odds  # noqa: E402
import read_g1  # noqa: E402
import read_gemma  # noqa: E402
import sides  # noqa: E402

FAKES = {
    'systemctl': '''#!/bin/bash
case "$*" in *show*) cat "$FARM/service";; *is-active*) test ! -e "$FARM/mute" || exit 1; test ! -e "$FARM/busy" || { echo active; echo inactive; exit 0; }; echo inactive; echo inactive; exit 3;; *) exit 0;; esac
''',
    'journalctl': '''#!/bin/bash
test -e "$FARM/journal" || { echo "-- No entries --"; exit 0; }
[[ "$*" == *--user* ]] && { echo "-- No entries --"; exit 0; }
cat "$FARM/journal"
''',
    'sha256sum': old.JUPITER['sha256sum'],
    'systemd-run': old.JUPITER['systemd-run'].replace('\n', '\necho "$*" >> "$FARM/units"\n', 1),
    'python3': f'#!/bin/bash\nexec {sys.executable} "$@"\n'}


class Ollama(ThreadingHTTPServer):
    """What the worker sees of Ollama. `then` maps a number of answers to something that happens after so many."""
    daemon_threads = True

    def __init__(self, farm, reply):
        super().__init__(('127.0.0.1', 0), Talk)
        self.farm, self.reply, self.then, self.scores, self.thinks, self.slow, self.zone, self.known = farm, reply, {}, 'yes', None, 0, timezone.utc, None
        self.held, self.asked, self.now, self.most, self.unloads, self.lock, self.beside, self.sizes, self.again = {}, [], 0, 0, 0, threading.Lock(), 5, 0, False
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def log(self, path):
        if (self.farm/'journal').exists():
            with (self.farm/'journal').open('a') as f:
                f.write(f'[GIN] 2026/12/24 - 20:00:00 | 200 | 1.2s | 127.0.0.1 | POST     "{path}"\n')

    def hold(self, name='gemma4:26b', keep=431, context=0):
        self.held[name] = dict(name=name, expires_at=(datetime.now(self.zone) + timedelta(seconds=keep)).isoformat().replace('+00:00', 'Z').replace('.', '.123') if keep else '', context_length=context)

    def handle_error(self, *_):
        pass  # a caller that hangs up


class Talk(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def say(self, x, status=200):
        text = json.dumps(x).encode()
        self.send_response(status)
        self.send_header('Content-Length', str(len(text)))
        self.end_headers()
        self.wfile.write(text)

    def do_GET(self):
        s = self.server
        self.say({'/api/ps': dict(models=list(s.held.values())), '/api/version': dict(version='0.0-test'),
                  '/api/tags': dict(models=[dict(name='other:1b', size=1), dict(name='gemma4:26b', digest='d'*64, size=18_000_000_000, details=dict(quantization_level='Q4_K_M'))])}[self.path])

    def do_POST(self):
        s, body = self.server, json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        if self.path == '/api/generate' and 'prompt' in body:  # a text whose tokens are counted: four letters each, and three before it
            assert body['raw'] and body['options']['num_ctx'] == s.asked[-1]['options']['num_ctx'] and body['prompt'][1] == '\n'
            s.sizes += 1
            s.log(self.path)
            s.hold()
            return self.say(dict(response='x', done=True, prompt_eval_count=3 + -(-len(body['prompt'][2:])//4), eval_count=1))
        if self.path == '/api/generate':
            assert body == dict(model='gemma4:26b', keep_alive=0), body
            s.unloads += 1
            s.held.pop('gemma4:26b', None)
            if s.again:  # somebody asks for it at once
                s.hold(keep=300)
            return self.say(dict(done=True, done_reason='unload'))
        with s.lock:
            s.now += 1
            s.most = max(s.most, s.now)
        try:
            if s.scores == 'refuse' and body.get('logprobs'):
                return self.say(dict(error='logprobs are not supported'), 400)
            time.sleep(s.slow)
            s.asked.append(body)
            text = s.reply(body['messages'][-1]['content']) if body['options']['num_predict'] > 1 else 'S'
            pieces = [text[k:k + 4] for k in range(0, len(text), 4)][:body['options']['num_predict']]
            text = ''.join(pieces)
            size = sum(len(m['content']) for m in body['messages'])//3
            got = dict(message=dict(role='assistant', content=text), done=True, done_reason='stop', prompt_eval_count=size, prompt_eval_cached_count=size//2, eval_count=len(pieces) + s.beside)
            if s.scores == 'yes' and body.get('logprobs'):
                got['logprobs'] = [dict(token=t, logprob=-.1*k) for k, t in enumerate(['<|channel>', 'thought\n', '<channel|>', *pieces, '<turn|>'])]
            if s.known is not None:  # an older Ollama: only what it reads anew counts
                got['prompt_eval_count'] = 1 if body['messages'] in s.known else size
                s.known.append(body['messages'])
            if s.thinks:
                s.thinks(got)
            s.log('/api/chat')
            s.hold(context=body['options']['num_ctx'])
            s.then.get(len(s.asked), lambda: None)()
            self.say(got)
        finally:
            with s.lock:
                s.now -= 1


class Farm(unittest.TestCase):
    """G1's made-up folders, version 3 after its `make`, version 4, and an Orin with the stand-in for Ollama."""

    def setUp(self):
        old.Steps.setUp(self)
        farm = self.farm
        old.Steps.step(self, 'make')
        (farm/'here').rename(farm/'v3')
        shutil.copytree(HERE.parent/'v2', farm/'v2', ignore=shutil.ignore_patterns('__pycache__'))
        (farm/'v4').mkdir()
        for f in ('gemma.py', 'gemma.sh', 'read_gemma.py', 'sides.py', 'steps.sh'):
            shutil.copy(HERE/f, farm/'v4')
        for d in ('orin', 'orin-bin'):
            (farm/d).mkdir()
        for f, text in FAKES.items():
            (farm/'orin-bin'/f).write_text(text)
            (farm/'orin-bin'/f).chmod(0o755)
        for f, text in old.FAKES.items():
            text = text.replace('jupiter|suby', 'jupiter|suby|orin').replace('exec bash', '[[ $host != orin ]] || export PATH="$FARM/orin-bin:$PATH"\nexec bash')
            (farm/'bin'/f).write_text(text)
        (farm/'service').write_text('NRestarts=0\nActiveState=active\n')
        (farm/'journal').write_text('[GIN] 2026/12/24 - 19:00:00 | 200 | 1s | 127.0.0.1 | POST     "/api/chat"\n')  # before our start
        self.ram(40)
        replies = json.loads((farm/'replies.json').read_text())
        # some made-up questions are in both rounds, with other answers
        practice, full = ({r['messages'][-1]['content']: replies[r['id']] for r in map(json.loads, f.read_text().splitlines())} for f in (farm/'v3/run/practice-made/practice-requests.jsonl', farm/'g1/run/development-requests.jsonl'))
        self.ollama = Ollama(farm, lambda x: f"```sql\n{(full if (self.job/'full').exists() else practice)[x]};\n```")
        self.addCleanup(self.ollama.server_close)
        self.addCleanup(self.ollama.shutdown)
        self.env |= dict(ORIN='orin', OLLAMA_PORT=str(self.ollama.server_port), TICK='0.02')
        self.run_, self.job = farm/'v4/run', farm/'orin/deco-scratch/tri1-g2-gemma'

    def ram(self, gb):
        new = self.farm/'meminfo.new'
        new.write_text(f'MemTotal: 64000000 kB\nMemAvailable: {int(gb*1e9/1024)} kB\n')
        new.replace(self.farm/'meminfo')  # in one move, because the worker reads it all the time

    def step(self, words, ok=True, **env):
        got = subprocess.run(['bash', str(self.farm/'v4/steps.sh'), *words.split()], env=self.env | env, capture_output=True, text=True, timeout=300)
        self.assertEqual(got.returncode == 0, ok, (words, got.stdout[-3000:], got.stderr[-3000:]))
        for q in self.questions:
            self.assertNotIn(q, got.stdout + got.stderr)
        return got.stdout

    def practice(self, ok=True, **env):
        """The practice run as far as Orin, and what its log and its status say."""
        self.step('pins')
        self.step('start practice', ok=ok, **env)
        return (self.job/'practice.log').read_text(), (self.job/'practice.status').read_text().strip()


class Steps(Farm):
    def test_every_step_in_order(self):
        self.step('start practice', ok=False)
        self.step('pins')
        self.assertEqual(sorted(p.name for p in self.job.iterdir()), ['PINS.sha256', 'gemma.py', 'gemma.sh', 'practice-examples.jsonl', 'practice-requests.jsonl'])
        self.assertEqual(self.job.stat().st_mode & 0o777, 0o700)
        self.assertIn('practice has not finished', self.step('start full', ok=False))
        self.assertIn('never started', self.step('finish practice', ok=False))
        self.step('start practice')
        self.assertIn('a practice run has started', self.step('pins', ok=False))
        said = self.step('finish practice')
        for words in ('s a question, the slowest', 'least memory 40.0 GB', '1217 questions would take', 'No thought.', 'the same rows in the same order in 16', 'gemma right 16', 'still 0', 'the model is unloaded', 'looks and pauses included', 'without scores of their own: 0'):
            self.assertIn(words, said)
        self.assertFalse((self.job/'full-requests.jsonl').exists())
        self.assertEqual(self.ollama.unloads, 1)
        self.step('start full')
        self.assertIn('\n0', self.step('look full'))
        self.step('mark', ok=False)
        said = self.step('finish full')
        self.assertIn('80 pairs', said)
        self.assertIn('the folder on Orin is gone', said)
        self.assertFalse(self.job.exists())
        self.assertEqual((self.ollama.unloads, self.ollama.held, self.ollama.most), (2, {}, 1))
        self.assertIn('first: mark', self.step('read', ok=False))
        self.step('mark')
        self.assertEqual(json.loads((self.run_/'full/marks.json').read_text())['gemma'], self.second_marks)
        got = json.loads(self.step('read'))
        first = json.loads((self.farm/'g1/run/development/marks.json').read_text())['written']
        count = got['beside']['measured']['all']
        self.assertEqual((count['repaired'], count['spoiled']), (sum(self.second_marks[i] and not first[i] for i in first), sum(first[i] and not self.second_marks[i] for i in first)))
        self.assertIn('read already', self.step('read', ok=False))
        self.assertEqual([x for x in (self.farm/'said').read_text().splitlines() if 'key.jsonl' in x and not x.startswith('suby: ')], [])

    def test_a_finish_that_fails_on_suby_may_be_repeated_and_the_questions_go_only_then(self):
        self.step('pins')
        self.step('start practice')
        self.step('finish practice')
        self.step('start full')
        groups = self.farm/'suby/deco-scratch/tri1-g1-sql/out/development-groups.json'
        groups.rename(groups.with_suffix('.away'))
        self.step('finish full', ok=False)
        self.assertTrue(self.job.exists())
        groups.with_suffix('.away').rename(groups)
        self.step('finish full')
        self.assertFalse(self.job.exists())

    def test_a_changed_file_stops_it_and_clean_takes_everything_away(self):
        self.step('pins')
        worker = self.job/'gemma.py'
        worker.write_text(worker.read_text() + '\n')
        self.step('start practice', ok=False)
        self.assertEqual((self.job/'practice.status').read_text().strip(), '9')
        self.assertEqual(self.ollama.asked, [])
        self.assertIn('ended with status 9', self.step('finish practice', ok=False))
        (self.farm/'busy').touch()
        self.assertIn('still going', self.step('clean', ok=False))
        self.assertIn('still going', self.step('start practice', ok=False))
        (self.farm/'busy').rename(self.farm/'mute')  # an Orin that doesn't say
        self.assertIn('does not say', self.step('clean', ok=False))
        (self.farm/'mute').unlink()
        self.step('clean')
        self.assertFalse(self.job.exists())
        rule = self.farm/'v4/sides.py'
        self.step('pins')
        rule.write_text(rule.read_text().replace('AHEAD = .25, ', 'AHEAD = .24, '))
        self.assertIn('the code changed', self.step('start practice', ok=False))


class Worker(Farm):
    def test_what_it_asks(self):
        said, status = self.practice(PAUSE='0.01')
        self.assertEqual(status, '0', said)
        asked = self.ollama.asked
        self.assertEqual(len(asked), 1 + 4 + 1 + 16)  # the longest prompt twice, the longest of the other databases, a load with the small context, the questions
        shown = [json.loads(x) for x in (self.job/'practice-examples.jsonl').read_text().splitlines()]
        want = {r['messages'][-1]['content']: r['messages'] for r in map(json.loads, (self.job/'practice-requests.jsonl').read_text().splitlines())}
        for body in asked:
            system, *turns, user = body['messages']
            self.assertEqual([system, user], want[user['content']])
            self.assertEqual([(t['role'], t['content']) for t in turns], [y for x in shown for y in (('user', x['question']), ('assistant', x['answer']))])
            self.assertEqual((body['model'], body['think'], body['truncate'], body['shift'], body['stream'], body['keep_alive']), ('gemma4:26b', False, False, False, False, '431s'))
            self.assertEqual({k: body['options'][k] for k in ('temperature', 'top_k', 'seed', 'repeat_penalty')}, dict(temperature=0, top_k=1, seed=1, repeat_penalty=1.0))
        longest = max(sum(len(m['content']) for m in b['messages'])//3 for b in asked)
        small = asked[-1]['options']['num_ctx']
        self.assertTrue(longest + 200 < small <= longest + 200 + 32 + 256 and small % 256 == 0, (longest, small))
        self.assertEqual([(b['options']['num_predict'], b['options']['num_ctx']) for b in asked], [(1, 3072)]*5 + [(1, small)] + [(200, small)]*16)
        self.assertEqual(self.ollama.most, 1)
        rows, receipt = [json.loads(x) for x in (self.job/'practice/records.jsonl').read_text().splitlines()], json.loads((self.job/'practice/receipt.json').read_text())
        for r in rows:
            self.assertEqual((''.join(r['answer'].split()) != '', r['hidden'], len(r['logp']), r['ended']), (True, 5, r['tokens'] - 5, True))
        self.assertEqual((receipt['restarts'], receipt['scores'], receipt['digest'], receipt['pause'], receipt['context'], receipt['requests_in_the_log'], receipt['our_requests']), ('0', True, 'd'*64, .01, small, 22, 22))
        self.assertEqual([p.stat().st_mode & 0o077 for p in self.job.rglob('*') if 'practice' in p.parts[-2]], [0]*3)

    def test_it_does_without_scores_or_a_log(self):
        for scores in ('no', 'refuse'):
            with self.subTest(scores):
                self.ollama.scores = scores
                if scores == 'refuse':
                    (self.farm/'journal').unlink()
                    self.step('clean')
                said, status = self.practice()
                self.assertEqual(status, '0', said)
                self.assertIn('scores of tokens no', said)
                self.assertEqual('may not be read' in said, scores == 'refuse')
                self.assertIn('without scores of their own: 16, because', said)
                self.assertEqual({(r['logp'], r['hidden']) for r in map(json.loads, (self.job/'practice/records.jsonl').read_text().splitlines())}, {(None, 5)})  # Ollama counted them
                self.assertEqual(self.ollama.sizes, 17)  # each answer once, and an empty text
                self.ollama.sizes = 0

    def test_scores_of_another_text_are_never_taken(self):
        self.ollama.thinks = lambda got: got.update(logprobs=[dict(token='hm', logprob=-9.)]*len(got['logprobs']))
        said, status = self.practice()
        self.assertEqual(status, '0', said)
        self.assertIn('answers without scores of their own: 16\n', said)
        self.assertEqual({(r['logp'], r['hidden']) for r in map(json.loads, (self.job/'practice/records.jsonl').read_text().splitlines())}, {(None, 5)})

    def test_a_thought_shows_without_scores_too(self):
        for beside, asked in ((70, 7), (13, 22)):  # plainly too many tokens for such an answer: at once. One more than allowed: at the end
            with self.subTest(beside):
                self.ollama.scores, self.ollama.beside, self.ollama.asked = 'no', beside, []
                said, status = self.practice(ok=False)
                self.assertEqual((status, len(self.ollama.asked)), ('4', asked), said)
                self.assertIn(f'{beside} tokens were written beside the answer', said)
                self.assertNotIn('gemma4:26b', self.ollama.held)
                self.step('clean')

    def test_an_ollama_that_counts_only_what_it_reads_anew(self):
        self.ollama.known = []
        said, status = self.practice()
        self.assertEqual(status, '0', said)
        self.assertIn('a fifth more room', said)
        asked = self.ollama.asked
        whole = max(sum(len(m['content']) for m in b['messages'])//3 for b in asked)
        self.assertGreaterEqual(asked[-1]['options']['num_ctx'], 1.2*whole + 200)

    def test_the_times_that_ollama_writes_are_read_in_any_zone(self):
        self.ollama.zone = timezone(timedelta(hours=-5))
        said, status = self.practice()
        self.assertEqual(status, '0', said)

    def test_what_stops_it(self):
        o, spoil = self.ollama, lambda **x: lambda got: got['message'].update(x)
        cases = {
            'less than 10 GB in the middle': (7, 'memory available', 12, lambda: self.ram(9.5)),
            'the service restarted': (10, 'restarts and state', 12, lambda: (self.farm/'service').write_text('NRestarts=1\nActiveState=active\n')),
            'the service stopped': (10, 'restarts and state', 12, lambda: (self.farm/'service').write_text('NRestarts=0\nActiveState=inactive\n')),
            'another model': (6, 'not ours: qwen3:8b', 12, lambda: o.hold('qwen3:8b', 300)),
            'our model used by somebody': (11, 'somebody else uses our model', 12, lambda: o.hold(keep=300)),
            'our model kept for good by somebody': (11, 'somebody else uses our model', 12, lambda: o.hold(keep=10**9)),
            'our model gone': (6, 'no longer holds our model', 12, o.held.clear),
            'a request in the log': (11, 'not ours', 12, lambda: o.log('/v1/chat/completions')),
            'a thought in its own field': (4, 'a thought was written', 6, lambda: setattr(o, 'thinks', spoil(thinking='let me see'))),
            'a thought in the answer': (4, 'a thought was written', 6, lambda: setattr(o, 'thinks', spoil(content='<|channel>thought hm<channel|>SELECT 1'))),
            'a thought that only the count shows': (4, 'beside the answer', 6, lambda: setattr(o, 'beside', 60))}
        for name, (code, words, after, how) in cases.items():
            with self.subTest(name):
                o.then, o.asked, o.unloads, o.thinks, o.beside = {after: how}, [], 0, None, 5
                o.held.clear()
                said, status = self.practice(ok=False)
                self.assertEqual(status, str(code), said)
                self.assertRegex(said, 'STOPPED: .*' + words)
                self.assertLessEqual(len(o.asked), after + 1)  # it looks at everything before every question
                self.assertEqual(('gemma4:26b' in o.held, 'THE MODEL STAYS LOADED' in said, 'the model is unloaded' in said), (code == 11, code == 11, code != 11), said)
                if code == 11:
                    self.assertEqual(o.unloads, 0)
                self.assertFalse((self.job/'practice/loaded').exists())
                self.assertFalse((self.job/'practice/receipt.json').exists())
                said = self.step('finish practice', ok=False)
                self.assertIn(f'ended with status {code}', said)
                self.assertEqual('SOMEBODY ELSE USES' in said, code == 11)
                self.ram(40)
                (self.farm/'service').write_text('NRestarts=0\nActiveState=active\n')
                self.step('clean')

    def test_what_keeps_it_from_starting(self):
        cases = {'a model is loaded': (6, 'did not load', lambda: self.ollama.hold('qwen3:8b', 300)), 'ours is loaded already': (6, 'did not load', lambda: self.ollama.hold()), 'too little room for the model': (7, 'the model needs', lambda: self.ram(31)),
                 'the service is down': (10, 'restarts and state', lambda: (self.farm/'service').write_text('NRestarts=3\nActiveState=failed\n')), 'no such service': (10, 'unknown', lambda: (self.farm/'service').write_text(''))}
        for name, (code, words, how) in cases.items():
            with self.subTest(name):
                how()
                said, status = self.practice(ok=False)
                self.assertEqual((status, self.ollama.asked, self.ollama.unloads), (str(code), [], 0), said)
                self.assertRegex(said, words)
                self.ollama.held.clear()
                self.ram(40)
                (self.farm/'service').write_text('NRestarts=0\nActiveState=active\n')
                self.step('clean')

    def start(self):
        """The worker itself, in the background, held up in a long answer."""
        self.step('pins')
        self.ollama.then = {8: lambda: setattr(self.ollama, 'slow', 30)}
        env = self.env | dict(PATH=f"{self.farm/'orin-bin'}:{self.env['PATH']}")
        job = subprocess.Popen(['bash', 'gemma.sh', 'practice'], cwd=self.job, env=env, start_new_session=True)
        for _ in range(500):
            if self.ollama.slow and self.ollama.now:
                time.sleep(.2)
                return job
            time.sleep(.02)
        self.fail('it never came to the long answer')

    def test_a_stop_from_outside_or_low_memory_cuts_a_long_answer_and_unloads(self):
        for how, code in ((lambda job: os.killpg(job.pid, signal.SIGTERM), 5), (lambda job: self.ram(9), 7)):
            job = self.start()
            begin = time.time()
            how(job)
            self.assertEqual(job.wait(timeout=20), code)
            self.assertLess(time.time() - begin, 10)
            self.assertIn('the model is unloaded', (self.job/'practice.log').read_text())
            self.assertNotIn('gemma4:26b', self.ollama.held)
            self.ollama.slow, self.ollama.asked = 0, []
            self.ram(40)
            self.step('clean')

    def test_if_the_worker_is_killed_its_shell_unloads_the_model(self):
        job = self.start()
        subprocess.run(['pkill', '-KILL', '-g', str(job.pid), '-f', 'gemma.py practice'], check=True)
        self.assertEqual(job.wait(timeout=20), 137)
        self.assertNotIn('gemma4:26b', self.ollama.held)
        self.ollama.slow = 0

    def test_whoever_stops_it_a_model_that_somebody_else_uses_stays(self):
        kill = lambda job: subprocess.run(['pkill', '-KILL', '-g', str(job.pid), '-f', 'gemma.py practice'], check=True)
        for name, how, code in (('stopped', lambda job: os.killpg(job.pid, signal.SIGTERM), 11), ('killed, and its shell comes after it', kill, 11), ('low memory, which comes first', lambda job: self.ram(9), 7)):
            with self.subTest(name):
                job = self.start()
                self.ollama.hold(keep=300)
                how(job)
                self.assertEqual(job.wait(timeout=20), code)
                said = (self.job/'practice.log').read_text()
                self.assertEqual(((self.job/'practice.status').read_text().strip(), 'gemma4:26b' in self.ollama.held, 'THE MODEL STAYS LOADED' in said, self.ollama.unloads), (str(code), code == 11, code == 11, int(code == 7)), said)
                self.assertFalse((self.job/'practice/loaded').exists())
                self.ollama.slow, self.ollama.asked = 0, []
                self.ollama.held.clear()
                self.ram(40)
                self.step('clean')

    def test_somebody_who_loads_it_right_after_us_keeps_it(self):
        self.ollama.again = True
        said, status = self.practice()
        self.assertEqual((status, self.ollama.unloads, 'gemma4:26b' in self.ollama.held), ('0', 1, True), said)
        self.assertIn('THE MODEL STAYS LOADED', said)
        self.assertTrue(json.loads((self.job/'practice/receipt.json').read_text())['left_loaded'])

    def test_systemd_waits_until_the_model_is_unloaded(self):
        self.practice()
        wait = int(re.search(r'--property=TimeoutStopSec=(\d+) ', (self.farm/'units').read_text()).group(1))
        self.assertGreaterEqual(wait, 180)
        self.assertGreaterEqual(wait, 2*(gemma.UNLOAD + 30))  # gemma.py may need all its time, and then gemma.sh tries again


def gemma_folder(root, good, seed=5, scores=True, databases=20, queries=30):
    """G1's made-up folder and Gemma's answers to it. `good` is how often Gemma is right if Inkling was, and if it wasn't."""
    one, two = old.round_(root, databases=databases, queries=queries)
    rng, marks, runs = np.random.default_rng(seed), json.loads((one/'marks.json').read_text())['written'], json.loads((one/'runs.json').read_text())
    pairs, right, rows = {}, {}, []
    for i, m in marks.items():
        right[i] = bool(rng.random() < good[not m])
        gone = bool(not right[i] and rng.random() < .2)
        same = bool(m and right[i] or not m and not right[i] and not gone and not any(runs[i]) and rng.random() < .5)
        pairs[i] = [int(gone), 0, int(same and i[-1] != '7'), int(same)]  # some have the same rows in another order
        k = int(rng.integers(12, 40))
        rows.append(dict(id=i, answer='SELECT 2', ended=i[-2:] != '05', tokens=k + 5, hidden=5, prompt_tokens=900, cached=800, seconds=1.5, logp=[float(-abs(x)) for x in rng.normal(0, .2*np.exp(rng.normal(0 if right[i] else 1, .9)), k)] if scores else None))
    shutil.rmtree(two)
    two.mkdir()
    (two/'records.jsonl').write_text(old.lines(rows))
    (two/'answers.jsonl').write_text(old.lines(dict(id=r['id'], answer=r['answer']) for r in rows))
    (two/'pairs.json').write_text(json.dumps(pairs))
    (two/'marks.json').write_text(json.dumps(dict(gemma=right)))
    receipt(two, len(rows), scores, rows)
    return one, two


def receipt(two, count, scores=True, rows=()):
    (two/'receipt.json').write_text(json.dumps({f.split('.')[0]: old.sha(two/f) for f in ('answers.jsonl', 'records.jsonl')} | dict(count=count, seconds_a_question=1.5, written=sum(r['tokens'] for r in rows), read=900*count, cached=800*count, hidden=5*count, without_scores=0 if scores else count, context=2048, digest='d', ollama='0', scores=scores, least_memory_gb=20)))


class Reading(unittest.TestCase):
    def test_the_counts_the_lists_and_g1s_own_words(self):
        for scores in (True, False):
            with tempfile.TemporaryDirectory() as root, self.subTest(scores):
                one, two = gemma_folder(root, (.85, .5), scores=scores)
                said = old.published(one)
                got = read_gemma.read(one, two, said)
                first, second, pairs = json.loads((one/'marks.json').read_text())['written'], json.loads((two/'marks.json').read_text())['gemma'], json.loads((two/'pairs.json').read_text())
                n = got['beside']['measured']['all']
                self.assertEqual((n['requests'], n['both_right'], n['repaired'], n['spoiled'], n['both_wrong']['all']), (600, *(sum(first[i] == a and second[i] == b for i in first) for a, b in ((1, 1), (0, 1), (1, 0), (0, 0)))))
                self.assertEqual(n['both_wrong']['same_rows'], sum(not first[i] and pairs[i][2] for i in first))
                self.assertEqual(sum(v for k, v in n['both_wrong'].items() if k != 'all'), n['both_wrong']['all'])
                self.assertEqual(got['beside']['measured']['quarter_that_words_doubts_most']['requests'], 150)
                self.assertEqual(got['beside']['finding_inklings_wrong_queries']['one_list']['words'], json.loads(json.dumps(old.twice.before(one, said)))['one_list']['words'])
                self.assertEqual(got['verdict']['right']['stay with Inkling'], sum(first.values()))
                self.assertEqual(got['verdict']['right']['Gemma alone'], sum(second.values()))
                self.assertEqual(got['verdict']['opens'], got['verdict']['lead'] >= sides.AHEAD)
                self.assertEqual(len(got['verdict']['leads']), 11)

    def test_each_answer_is_doubted_by_its_own_marks(self):
        with tempfile.TemporaryDirectory() as root, mock.patch.object(sides, 'verdict', wraps=sides.verdict) as rule:
            read_gemma.read(*(x := gemma_folder(root, (.75, .5))), old.published(x[0]))
        q = rule.call_args_list[0].args[0]
        torn = ~q['dead'] & ~q['gemma_dead'] & q['differ']  # both queries run and return other rows
        auc = lambda p, right: roc_auc_score(~q[right][torn], q[p][torn])
        self.assertGreater(auc('p_gemma', 'gemma'), auc('p', 'gemma') + .1)
        self.assertGreater(auc('own', 'gemma'), .6)
        self.assertGreater(auc('p', 'inkling'), auc('p_gemma', 'inkling') + .1)

    def test_the_rule_pays_what_the_run_cost_and_the_free_numbers_add_up(self):
        with tempfile.TemporaryDirectory() as root, mock.patch.object(sides, 'verdict', wraps=sides.verdict) as rule:
            one, two = gemma_folder(root, (.75, .5))
            got = read_gemma.read(one, two, old.published(one))
            ids, records, pairs = read_g1.load(one)[0], {r['id']: r for r in map(json.loads, (two/'records.jsonl').read_text().splitlines())}, json.loads((two/'pairs.json').read_text())
        first = rule.call_args_list[0]
        q, written = first.args[0], sum(r['tokens'] for r in records.values())
        self.assertEqual(first.kwargs['gemma'], (written + 600*100/7, 900.))
        self.assertEqual(got['beside']['may_ask'], sides.sizes(600, 20, (written + 600*100/7, 900.)))
        np.testing.assert_array_equal(q['differ'], [not pairs[i][2] for i in ids])
        self.assertTrue(any(pairs[i][3] and not pairs[i][2] for i in ids))
        free, quarter = got['beside']['free'], sides.top(q['words'], 150)
        i, g, dead = q['inkling'], q['gemma'], q['dead']
        self.assertAlmostEqual(free['spoiled_share']['factor'], ((i & ~g & quarter).sum()/(i & quarter).sum())/((i & ~g & ~quarter).sum()/(i & ~quarter).sum()), places=1)
        self.assertEqual(free['repaired_among_inklings_failed_queries'], dict(failed=int(dead.sum()), repaired=int((dead & g).sum())))
        part = got['beside']['measured']['that_quarter_without_inklings_failed_queries']
        self.assertEqual((part['requests'], part['repaired']), (150 - int(dead.sum()), int((quarter & ~dead & ~i & g).sum())))
        swap = free['where_the_likelier_answer_is_gemmas']['all']
        self.assertEqual(i.sum() + swap['repaired'] - swap['spoiled'], first.args[0]['inkling'].sum() + got['verdict']['right']['the likelier of the two, and nobody else'] - got['verdict']['right']['stay with Inkling'])
        self.assertEqual(free['cut_at_the_cap'], dict(answers=20, right=int(sum(g[k] for k, x in enumerate(ids) if x[-2:] == '05'))))
        self.assertEqual(free['hidden_tokens'], dict(all=3000, most_in_one_answer=5))
        for x in (*free['auc_without_failed_queries']['inklings_mistakes'].values(), *free['auc_without_failed_queries']['gemmas_mistakes'].values()):
            self.assertTrue(.55 < x < .99, x)
        self.assertAlmostEqual(free['auc_without_failed_queries']['inklings_mistakes']['words'], roc_auc_score(~i[~dead], q['words'][~dead]), places=3)

    def test_an_answer_without_scores_of_its_own_counts_as_usual(self):
        with tempfile.TemporaryDirectory() as root:
            one, two = gemma_folder(root, (.85, .5), databases=6, queries=8)
            rows = [json.loads(x) for x in (two/'records.jsonl').read_text().splitlines()]
            rows[3]['logp'] = None
            (two/'records.jsonl').write_text(old.lines(rows))
            receipt(two, 48, rows=rows)
            ids, first, _ = read_g1.load(one)
            x, at = read_gemma.replies(two, ids, first.dead)[0], ids.index(rows[3]['id'])
        np.testing.assert_allclose(x[at, 3:], np.median(np.delete(x[:, 3:], at, 0), axis=0))
        self.assertTrue((x[at, 3:] < 0).all())

    def test_no_mark_of_gemmas_on_a_database_reaches_the_choice_there(self):
        with tempfile.TemporaryDirectory() as root:
            one, two = gemma_folder(root, (.85, .5))
            ids, rows, _ = read_g1.load(one)
            extra, own, records, gemma, _ = read_gemma.replies(two, ids, rows.dead)
            gone, here = extra[:, 2].astype(bool), rows.database == 'd03'
            make = lambda right: replace(rows, wrong=~right, dead=gone, ordinary=own)
            a, b = (read_gemma.own_doubt(make(x)) for x in (gemma, np.where(here & ~gone, ~gemma, gemma)))
            np.testing.assert_array_equal(a[here], b[here])
            self.assertTrue((a[~here] != b[~here]).any())

    def test_files_that_do_not_fit_stop_it(self):
        def change(f, how):
            def go(two):
                x = json.loads((two/f).read_text())
                how(x)
                (two/f).write_text(json.dumps(x))
            return go

        def doubled(two):
            for f in ('records.jsonl', 'answers.jsonl'):
                text = (two/f).read_text()
                (two/f).write_text(text + text.splitlines()[0] + '\n')
            receipt(two, 49)

        def swap(two):
            pairs, marks = json.loads((two/'pairs.json').read_text()), json.loads((two/'marks.json').read_text())
            i = next(i for i, x in pairs.items() if x[2])
            marks['gemma'][i] = not marks['gemma'][i]
            (two/'marks.json').write_text(json.dumps(marks))
        cases = dict(doubled=(doubled, 'other questions'), swapped=(swap, 'different marks'), changed=(lambda two: (two/'answers.jsonl').write_text(''), 'receipt'), pair_gone=(change('pairs.json', lambda x: x.popitem()), 'other questions'),
                     mark_gone=(change('marks.json', lambda x: x['gemma'].popitem()), 'other questions'), missing=(lambda two: (two/'marks.json').unlink(), 'marks.json'))
        for name, (how, words) in cases.items():
            with tempfile.TemporaryDirectory() as root, self.subTest(name):
                one, two = gemma_folder(root, (.85, .5), databases=6, queries=8)
                how(two)
                with self.assertRaisesRegex((ValueError, OSError), words):
                    read_gemma.read(one, two, {})


class Rule(unittest.TestCase):
    def setUp(self):
        """1,000 requests. Inkling fails on 0 to 249. Gemma mends 0 to 99 of them and spoils 900 to 949. Every doubt is right about its own side."""
        n = 1000
        i, g = np.arange(n) >= 250, np.ones(n, bool)
        g[100:250] = g[900:950] = False
        self.q = dict(inkling=i, gemma=g, dead=np.zeros(n, bool), gemma_dead=np.zeros(n, bool), differ=i != g, words=1.*~i, new_list=1.*~i, own=1.*~g, p=np.where(i, .1, .9), p_gemma=np.where(g, .1, .9))
        self.perfect = {k: 1. for k in sides.DECIDES}

    def test_each_side_does_what_its_name_says(self):
        s = sides.sizes(1000, 30)
        got = sides.sides(self.q, s | dict(thinks_new_list=s['thinks']))
        right = lambda k: int(got[k][0].sum())
        self.assertEqual([right(k) for k in ('stay with Inkling', 'Gemma alone', 'Gemma wherever the two differ', "Gemma where Inkling's query fails", 'the likelier of the two, and nobody else', sides.NEW)], [750, 800, 800, 750, 850, 850])
        self.assertEqual(s['k'], 250)
        self.assertTrue(s['k'] < s['longer'] < s['without_inkling'] < 1000 and s['longer'] == 250 + int((1000*49 + 30*1217/7)/254))
        self.assertEqual(s['without_inkling'], 250 + int((1000*72 + 30*1217/7)/254))  # Inkling's opening is saved too
        dear = sides.sizes(1000, 30, (100_000, 1.))
        self.assertEqual((dear['longer'], dear['without_inkling'], dear['k']), (250 + int(100_000/254), s['without_inkling'], 250))
        self.assertEqual(sides.sizes(1000, 30, (1., 10_500.))['longer'], 250 + int(10_500/sides.DECIDER.seconds))
        self.assertEqual([int(got[k][1].sum()) for k in (sides.NEW, 'words asks the decider as often', 'words asks the decider more often', sides.OUTSIDE, 'stay with Inkling')], [250, 250, s['longer'], s['without_inkling'], 0])
        self.assertEqual([int(got[k][2].sum()) for k in ('words asks as often, then Inkling thinks', 'Inkling thinks, by words', sides.NEW)], [s['below'], s['thinks'], 0])
        self.assertTrue(got[sides.NEW][1][100:250].all())  # both are wrong there, and both doubts say so

    def test_a_rival_stops_where_its_list_does_best_and_more_money_never_hurts_it(self):
        s = sides.lengths(self.q, 30)
        self.assertEqual((s['longer'], s['without_inkling'], s['below'], s['thinks']), (250, 200, 0, 250))  # the doubts are perfect, so past the wrong answers it only spoils
        rng, last = np.random.default_rng(3), {}
        q = odds.scored(odds.draw(rng, where := odds.places(rng), *odds.FORECAST), where=where)
        for tokens in (1e4, 5e4, 1e5, 4e5):
            told = sides.verdict(q, 36, gemma=(tokens, 1.))
            for k, v in told['right'].items():
                self.assertGreaterEqual(v, last.get(k, 0), k)
            for k, v in told['asks'].items():
                self.assertLessEqual(v, sides.sizes(1217, 36, (tokens, 1.))[k.replace('_new_list', '')])
            last = told['right']

    def test_a_dead_answer_of_gemmas_is_never_taken(self):
        self.q['gemma_dead'][100:250] = True
        self.q['dead'][:120] = True
        got = sides.sides(self.q, sides.lengths(self.q, 30))
        self.assertEqual(int(got["Gemma where Inkling's query fails"][0].sum()), 850)
        self.assertTrue(got[sides.NEW][1][100:120].all())  # both dead: first of all
        self.q['gemma_dead'][900:950] = True  # Gemma's query fails where Inkling was right
        self.assertEqual(int(sides.sides(self.q, sides.lengths(self.q, 30))['Gemma wherever the two differ'][0].sum()), 850)

    def test_the_verdict_is_the_lead_over_the_nearest(self):
        got = sides.verdict(self.q, 30, decides=self.perfect)
        self.assertEqual(got['right'][sides.NEW], 1000)
        self.assertEqual(got['lead'], min(got['leads'].values()))
        self.assertEqual((got['lead'], got['opens']), (0, False))  # with a perfect decider and perfect doubts `words` alone is perfect too
        self.assertTrue(sides.verdict(self.q, 30, decides=self.perfect, ahead=0)['opens'])

    def test_the_assumed_rates_are_the_ones_of_the_simulation_and_of_versions_2_and_3(self):
        got = odds.rates(np.random.default_rng(3))
        for table, want in ((got['decider'], sides.DECIDES), (got['thought'], sides.THINKS)):
            for k in want:
                self.assertAlmostEqual(table[k], want[k], delta=.02)
        q = odds.draw(np.random.default_rng(4), np.arange(300_000)//13, *odds.FORECAST)
        for name, mends, spoils in (('decider', .60, .10), ('thought', .30, .07)):
            self.assertAlmostEqual(q[name][~q['inkling']].mean(), mends, delta=.015)
            self.assertAlmostEqual(1 - q[name][q['inkling']].mean(), spoils, delta=.015)


if __name__ == '__main__':
    unittest.main()
