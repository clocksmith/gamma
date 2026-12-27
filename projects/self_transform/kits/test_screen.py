"""behind.py, judge.py, kit_read.py and kit_read.sh on made-up answers from a public seed. No model runs. usage: python3 test_screen.py [TOKENIZER.json]

With Inkling's tokenizer (needs tokenizers, torch and a C compiler) it also counts the prompts with kit_read.py, as the run will.
"""
import contextlib
from hashlib import sha256
import io
import json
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

import behind
import catalog
import judge
import lookup
import words

HERE = Path(__file__).resolve().parent
TOKENIZER = Path(sys.argv.pop(1)).resolve() if len(sys.argv) > 1 and sys.argv[1].endswith('.json') else None
SHOP, TEST, _ = catalog.make('screen-test')
MACHINE = SHOP['machines'][0]
GOOD = dict(machine=MACHINE['name'], serial=MACHINE['revisions'][0]['first_serial'], job='fan', options=[])


def quiet(run, *args):
    shown = io.StringIO()
    with contextlib.redirect_stdout(shown):
        run(*args)
    return shown.getvalue()


class Facts(unittest.TestCase):
    def test_what_can_be_used(self):
        text = json.dumps(GOOD)
        for ok in (text, f'  {text}\n', f'```json\n{text}\n```', f'```\n{text}\n```', json.dumps(GOOD | dict(serial=str(GOOD['serial'])))):
            self.assertEqual(behind.facts(ok), GOOD)

    def test_what_cannot(self):
        text = json.dumps(GOOD)
        for bad in ('', 'fan', text[:-1], text + text, 'Here: ' + text, text + ' Good luck!', f'```json\n{text}', '[1]', 'null', '[["machine", "x"]]', text[:-1] + ', "job": "belt"}', text[:-1] + ', "why": ""}',
                    *(json.dumps(GOOD | x) for x in (dict(serial=None), dict(serial=1.5), dict(serial=True), dict(serial='about 5'), dict(job='motor'), dict(job=['fan']), dict(machine=None), dict(options='fax'), dict(options=['lid']), dict(options=None)))):
            self.assertIsInstance(behind.facts(bad), str, bad)


class Kit(unittest.TestCase):
    def test_right_facts_give_the_right_kit(self):
        """For every machine, revision, job and option, under each of its three names, also with a slip."""
        rng = random.Random(1)
        for m in SHOP['machines']:
            for r in range(len(m['revisions'])):
                for job in words.JOBS:
                    for fitted in ({}, *({o: True} for o in words.OPTIONS)):
                        case = dict(machine=m['name'], serial=catalog.serial(rng, m, r), job=job, fitted=fitted)
                        name = catalog.slip(rng, m[rng.choice(('name', 'sold_as', 'plate'))])
                        self.assertEqual(behind.kit(SHOP, dict(machine=name, serial=case['serial'], job=job, options=list(fitted))), (catalog.right(SHOP, case), 'used'), name)

    def test_no_kit(self):
        self.assertEqual(behind.kit(SHOP, GOOD | dict(machine='toaster'))[0], None)
        self.assertEqual(behind.kit(SHOP, GOOD | dict(serial=GOOD['serial'] - 1))[0], None)


class Run(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.at = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        quiet(catalog.main, 'screen-test', self.at/'draw')
        (self.at/'prompt.txt').write_text('Read this.\n\n{message}\n\nAnswer {"a": 1}.\n')
        quiet(behind.main, 'ask', self.at/'prompt.txt', self.at/'draw/requests.jsonl', self.at/'questions.jsonl')
        self.asked = behind.lines(self.at/'questions.jsonl')

    def run_of(self, change=lambda n, row: row, **receipt):
        """A run whose answers hold the true facts, found from the kit."""
        key, once = json.loads((self.at/'draw/key.json').read_text()), self.at/'run/once'
        shutil.rmtree(once.parent, ignore_errors=True)
        once.mkdir(parents=True)
        first = {}
        for m in SHOP['machines']:
            for r in m['revisions']:
                for j, k in r['kits'].items():
                    first.setdefault(SHOP['withdrawn'].get(k, k), dict(machine=m['name'], serial=r['first_serial'], job=j, options=[]))
            for e in m['exceptions']:
                first.setdefault(SHOP['withdrawn'].get(e['kit'], e['kit']), dict(machine=m['name'], serial=m['revisions'][0]['first_serial'], job=e['job'], options=[e['option']]))
        rows = [change(n, dict(id=q['id'], answer=json.dumps(first[key[q['id']]['kit']]), ended=True, think=dict(started=False))) for n, q in enumerate(self.asked)]
        (once/'answers.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
        sha = lambda p: sha256(p.read_bytes()).hexdigest()
        (once/'receipt.json').write_text(json.dumps(behind.SETTINGS | dict(data=sha(self.at/'questions.jsonl'), answers=sha(once/'answers.jsonl')) | receipt))

    def found(self):
        (self.at/'reader.json').unlink(missing_ok=True)
        return quiet(behind.main, 'find', self.at/'draw/catalog.json', self.at/'questions.jsonl', self.at/'run', self.at/'reader.json')

    def test_the_questions(self):
        requests = behind.lines(self.at/'draw/requests.jsonl')
        self.assertEqual([(q['id'], q['spec']) for q in self.asked], [(r['id'], f'Read this.\n\n{r["message"]}\n\nAnswer {{"a": 1}}.') for r in requests])
        self.assertTrue(all(set(q) == {'id', 'spec', 'code', 'shown'} and len(q['shown']) == 3 for q in self.asked))  # what the worker checks
        for bad in ('no mark', '{message} {message}'):
            (self.at/'bad.txt').write_text(bad)
            with self.assertRaises(SystemExit):
                behind.main('ask', self.at/'bad.txt', self.at/'draw/requests.jsonl', self.at/'other.jsonl')

    def test_marks(self):
        lookup.main(self.at/'draw/catalog.json', self.at/'draw/requests.jsonl', self.at/'lookup.json')
        alone = sum(lookup.solve(SHOP, t['message']) == t['kit'] for t in TEST)
        bad = lambda count: lambda n, row: row | dict([dict(ended=False), dict(answer='?'), dict(answer=row['answer'].replace('"machine": "', '"machine": "toaster'))][n % 3]) if n < count else row
        for wrong, verdict in ((0, 'stop'), (2, 'stop'), (3, 'go on')):
            self.run_of(bad(wrong))
            self.assertIn(f'{32 - wrong} of 32 answers could be used', self.found())
            said = quiet(judge.main, self.at/'draw/key.json', self.at/'reader.json', self.at/'lookup.json').splitlines()
            self.assertIn(f'| {32 - wrong} of 32 |', said[1])
            self.assertIn(f'| {alone} of 32 |', said[2])
            counts = [int(x) for x in re.findall(r'\d+', said[3])]
            self.assertEqual((sum(counts), counts[0] + counts[1], counts[0] + counts[2]), (32, 32 - wrong, alone))
            self.assertTrue(said[4].startswith(verdict))
            self.assertFalse({t['kit'] for t in TEST} & set(re.findall(r'\d+', ' '.join(said))))

    def test_refusals(self):
        for receipt in (dict(data='0'), dict(answers='0'), dict(opened=False), dict(arm='think'), dict(window=4096)):
            self.run_of(**receipt)
            with self.assertRaises(SystemExit, msg=receipt):
                self.found()
        for change in (lambda n, row: row | dict(id='kit-00'), lambda n, row: row | dict(think=dict(started=n == 5))):
            self.run_of(change)
            with self.assertRaises(SystemExit):
                self.found()
        (self.at/'short.json').write_text('{}')
        with self.assertRaises(SystemExit):
            judge.main(self.at/'draw/key.json', self.at/'short.json', self.at/'short.json')

    def test_the_practice(self):
        quiet(behind.main, 'practice', self.at/'prompt.txt', self.at/'practice')
        self.assertEqual(len(behind.lines(self.at/'practice/questions.jsonl')), 4)
        text = (self.at/'practice/questions.jsonl').read_text()
        style = [s for k in words.JOBS for s in words.B[k]] + [s for o in words.OPTIONS for side in words.B[o] for s in side]
        self.assertFalse([s for s in style if json.dumps(s)[1:-1] in text])


class Files(unittest.TestCase):
    def test_the_solved_messages_of_the_prompt(self):
        """Each answer that the prompt shows has a form that behind.py takes."""
        shown = re.findall(r'^Answer: (.+)$', (HERE/'prompt.txt').read_text(), re.M)
        self.assertEqual(len(shown), 3)
        self.assertTrue(all(isinstance(behind.facts(x), dict) for x in shown))

    def test_the_prompt(self):
        text = (HERE/'prompt.txt').read_text()
        self.assertTrue(text.isascii() and text.count(behind.MARK) == 1 and '<|' not in text)
        style = [s for k in words.JOBS for s in words.B[k]] + [s for o in words.OPTIONS for side in words.B[o] for s in side]
        self.assertFalse([s for s in style if s.lower() in text.lower()])  # nothing of the test's wording
        self.assertTrue(all(f'"{x}"' in text or re.search(rf'\b{x}\b', text) for x in (*words.JOBS, *words.OPTIONS)))

    def test_the_pins(self):
        pins = dict(reversed(x.split()) for x in (HERE/'KIT-PINS.sha256').read_text().splitlines())
        before = dict(reversed(x.split()) for x in (HERE.parent/'weak_spots/MADE.sha256').read_text().splitlines())
        for name in ('first.jsonl', 'second.jsonl', 'warmup.jsonl', 'weak.py', 'run.sh'):
            del before[name]
        own = {n: sha256((HERE/n).read_bytes()).hexdigest() for n in ('kit_read.py', 'kit_read.sh')}
        self.assertEqual(pins, before | own)

    @unittest.skipUnless(TOKENIZER, "needs Inkling's tokenizer")
    def test_the_count(self):
        pins = dict(reversed(x.split()) for x in (HERE/'KIT-PINS.sha256').read_text().splitlines())
        with tempfile.TemporaryDirectory() as folder:
            at = Path(folder)
            (at/'model').mkdir()
            shutil.copy(TOKENIZER, at/'model/tokenizer.json')
            everywhere = {}
            for path in HERE.parent.rglob('*.py'):
                if path.name in pins:
                    everywhere.setdefault((path.name, sha256(path.read_bytes()).hexdigest()), path)
            for name, pin in pins.items():
                if name.endswith('.py'):
                    shutil.copy(everywhere[name, pin], at/name)
            (at/'stub.c').write_text('void expert(void){}\n')  # a stand-in: the real one holds Inkling's experts, which a count never calls
            subprocess.run(['cc', '-shared', '-o', 'expert.so', 'stub.c'], cwd=at, check=True)
            quiet(behind.main, 'practice', HERE/'prompt.txt', at/'practice')
            count = lambda: subprocess.run([sys.executable, '-B', 'kit_read.py', 'none', 'practice/questions.jsonl', '--count'], cwd=at, env=os.environ | dict(MODEL=str(at/'model')), capture_output=True, text=True)
            said = count()
            self.assertEqual(said.returncode, 0, said.stderr[-500:])
            self.assertIn('4 questions, longest prompt', said.stdout)
            print(said.stdout.strip())
            rows = behind.lines(at/'practice/questions.jsonl')
            rows[0]['spec'] += ' word'*2000
            (at/'practice/questions.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
            said = count()
            self.assertNotEqual(said.returncode, 0)
            self.assertIn('leaves no room', said.stderr)


class Start(unittest.TestCase):
    """kit_read.sh with stand-ins for the programs that it starts, as in ../closed_thoughts/test_closed.py. The one for python3 does what the file `plan` says."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        (self.root/'bin').mkdir()
        shutil.copy(HERE/'kit_read.sh', self.root)
        for f in ('data', 'asked'):
            (self.root/f).write_text('x')
        (self.root/'plan').write_text('exit 0')
        for name, does in {'systemd-run': 'echo "$@" > unit\nwhile test "$1" != bash; do case $1 in --setenv=*) export "${1#--setenv=}";; esac; shift; done\nexec "$@"',
                           'python3': 'echo "$@" >> calls\n. ./plan', 'pgrep': 'test -e busy', 'timeout': 'shift; exec "$@"'}.items():
            (self.root/'bin'/name).write_text('#!/bin/bash\n' + does + '\n')
            (self.root/'bin'/name).chmod(0o755)
        self.memory(90)
        (self.root/'KIT-PINS.sha256').write_text(sha256(b'x').hexdigest() + '  data\n')

    def memory(self, gb):
        (self.root/'meminfo').write_text(f'MemAvailable: {gb*10**9//1024} kB\n')

    def start(self, *args):
        env = os.environ | dict(PATH=f"{self.root/'bin'}:{os.environ['PATH']}", MODEL='/m', MEMINFO=str(self.root/'meminfo'), TICK='.05')
        return subprocess.Popen(['bash', str(self.root/'kit_read.sh'), *(args or ('read', 'test', 'asked'))], cwd=self.root, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def text(self, name):
        file = self.root/name
        return file.read_text() if file.exists() else ''

    def test_reads_once_and_reports(self):
        self.assertEqual(self.start().wait(20), 0)
        self.assertEqual((self.text('test.status'), self.text('calls')), ('0\n', f'-Bu kit_read.py test {self.root}/asked\n'))
        self.assertIn('MemoryMax=50G', self.text('unit'))
        self.assertIn(f'[run-contract] run_name=tri1-kits-test pairs_input_spec={self.root}/asked ', self.text('test.log'))
        self.assertEqual(self.start().wait(20), 8)

    def test_a_failure_is_reported(self):
        (self.root/'plan').write_text('exit 3')
        self.assertEqual((self.start().wait(20), self.text('test.status')), (3, '3\n'))

    def test_count_starts_no_unit(self):
        self.assertEqual(self.start('count', 'asked').wait(20), 0)
        self.assertEqual((self.text('calls'), self.text('unit')), ('-B kit_read.py none asked --count\n', ''))

    def test_refuses(self):
        for args in (('read', '../x', 'asked'), ('read', 'test'), ('read', 'test', 'nothing')):
            self.assertEqual(self.start(*args).wait(20), 2)
        (self.root/'busy').write_text('')
        self.assertEqual(self.start().wait(20), 8)
        (self.root/'busy').unlink()
        self.memory(79)
        self.assertEqual(self.start().wait(20), 8)
        self.memory(90)
        (self.root/'test').mkdir()
        self.assertEqual(self.start().wait(20), 8)
        (self.root/'test').rmdir()
        (self.root/'data').write_text('y')
        self.assertEqual(self.start().wait(20), 9)
        self.assertEqual((self.text('calls'), self.text('unit'), self.text('test.status')), ('', '', ''))

    def test_stops_when_memory_runs_out(self):
        (self.root/'plan').write_text('exec sleep 15')
        job = self.start()
        while not self.text('calls'):
            time.sleep(.05)
        self.memory(20)
        self.assertEqual((job.wait(10), self.text('test.status')), (143, '143\n'))
        self.assertIn('stopped: under 30 GB', self.text('test.log'))


if __name__ == '__main__':
    unittest.main()
