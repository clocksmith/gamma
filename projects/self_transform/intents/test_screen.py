"""screen.py, intent_read.py and intent_read.sh on made-up messages and a made-up reader. Inkling doesn't run. usage: test_screen.py [TOKENIZER.json]

Two environments cover it, as for test_count.py: one with scikit-learn, one with torch, tokenizers and a C compiler. What is missing is skipped, and said to be.
"""
import contextlib
from hashlib import sha256
from importlib.util import find_spec
import io
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = Path(__file__).resolve().parent
TOKENIZER = Path(sys.argv.pop(1)).resolve() if len(sys.argv) > 1 and sys.argv[1].endswith('.json') else None  # before test_count, which would take it

import count
import made_up
import screen
from test_count import made

rows = lambda pairs: [dict(id=n, text=t, label=l) for n, (t, l) in enumerate(pairs)]


def quiet(run, *args, **more):
    shown = io.StringIO()
    with contextlib.redirect_stdout(shown):
        run(*args, **more)
    return shown.getvalue()


class Folder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.at = Path(self.tmp.name).resolve()


@unittest.skipUnless(find_spec('sklearn'), 'scikit-learn is missing')
class Prepare(Folder):
    def test_the_neighbours_are_the_count_s(self):
        items = rows(made(500, 7))
        items[1] = dict(items[1], text=items[0]['text'], label='aaa')
        near = screen.nearest(items[:400], [items[0]] + items[400:])
        self.assertEqual([[items[i]['label'] for i in x] for x in near], count.rivals(items[:400], [items[0]] + items[400:])[1])
        self.assertTrue(all(len(set(x)) == 5 for x in near))

    def test_the_questions(self):
        fitting, asked = made_up.parts()
        names = sorted(made_up.SOLVED)
        for q, x, near in zip(screen.ask(fitting, asked), asked, screen.nearest(fitting, asked)):
            opening, listed, _, *solved, new, _ = q['text'].split('\n\n')
            self.assertEqual(listed.split('\n'), [f'{n} {name}' for n, name in enumerate(names, 1)])
            self.assertEqual(new, 'New message: ' + ' '.join(x['text'].split()))
            self.assertEqual(solved, [f"Message: {fitting[i]['text']}\nIntent: {names.index(fitting[i]['label']) + 1}" for i in reversed(near)])
        self.assertIn('{novel}', q['text'])

    def test_files_and_no_leak(self):
        items = rows(made(1500, 8))
        fitting, asked = items[32:], items[:32]
        said = quiet(screen.prepare, fitting, asked, self.at/'a')
        other = [dict(x, label='hidden') for x in asked]
        quiet(screen.prepare, fitting, other, self.at/'b')
        files = sorted(p.name for p in (self.at/'a').iterdir())
        self.assertEqual(files, ['five.json', 'nearest.json', 'questions.jsonl', 'states-0.jsonl', 'states-1.jsonl', 'svm.json'])
        for name in files:  # what is asked and what the rivals say doesn't depend on the labels of the 32
            self.assertEqual((self.at/'a'/name).read_bytes(), (self.at/'b'/name).read_bytes())
        self.assertFalse([x for x in items if x['text'] in said or f'"{x["label"]}"' in said])
        states = [x for n in (0, 1) for x in screen.lines(self.at/f'a/states-{n}.jsonl')]
        self.assertEqual([x['id'] for x in states], [f'item-{n}' for n in range(32)] + [f'fit-{n}' for n in range(1468)])
        self.assertEqual([x['text'] for x in states], [x['text'] for x in items])

    def test_practice(self):
        quiet(screen.main, 'practice', self.at/'p')
        self.assertEqual(sorted(p.name for p in (self.at/'p').iterdir()), ['questions.jsonl', 'states-0.jsonl'])
        self.assertEqual((len(screen.lines(self.at/'p/questions.jsonl')), len(screen.lines(self.at/'p/states-0.jsonl'))), (4, 40))


class Answers(Folder):
    def setUp(self):
        super().setUp()
        text = 'x\n\n1 kite\n2 boat\n3 big lamp\n\ny'
        (self.at/'out').mkdir()
        (self.at/'out/questions.jsonl').write_text(''.join(json.dumps(dict(id=f'item-{n}', text=text)) + '\n' for n in range(4)))

    def run_of(self, answers=('1', ' 3\n', '0', 'boat'), arm='once', change=lambda r: r, **receipt):
        run = Path(tempfile.mkdtemp(dir=self.at))
        found = [dict(id=f'item-{n}', answer=a, ended=True, think=dict(started=False, closed=False, tokens=0)) for n, a in enumerate(answers)]
        (run/'answers.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in change(found)[::-1]))
        about = dict(screen.SETTINGS[arm], data=screen.digest(self.at/'out/questions.jsonl'), answers=screen.digest(run/'answers.jsonl'), steps=9, read_once=5, read_alone=7)
        (run/'receipt.json').write_text(json.dumps(about | receipt))
        return run

    def changed(self):
        run = self.run_of()
        (run/'answers.jsonl').write_text((run/'answers.jsonl').read_text().replace('"1"', '"2"'))
        return run

    def test_number(self):
        row = lambda a, ended=True: dict(answer=a, ended=ended)
        self.assertEqual([screen.number(row(a), 77) for a in ('1', '77', ' 12\n', '07')], [1, 77, 12, 7])
        for bad in ('78', '0', '', '12.', 'Intent 4', '4 5', '-4', '4\n\n5', '\u0664'):  # an Arabic-Indic four
            self.assertIs(type(screen.number(row(bad), 77)), str, bad)
        self.assertEqual(screen.number(row('12', False), 77), 'unfinished')

    def test_find(self):
        shown = quiet(screen.find, self.at/'out', 'once', self.run_of())
        self.assertEqual(screen.lines(self.at/'out/once.json'), ['kite', 'big lamp', '', ''])
        self.assertEqual(json.loads(shown.splitlines()[0])['usable'], 2)
        self.assertFalse('kite' in shown or 'lamp' in shown)

    def test_refuses(self):
        def thought(found):
            found[0]['think']['started'] = True
            return found
        for run in (self.run_of(level='0.7'), self.run_of(answer_cap=9), self.run_of(opened=False), self.run_of(data='x'), self.changed(),
                    self.run_of(change=lambda r: r[:-1]), self.run_of(change=lambda r: r + r[:1]), self.run_of(change=thought), self.run_of(arm='thought')):
            with self.assertRaises(SystemExit):
                quiet(screen.find, self.at/'out', 'once', run)
        quiet(screen.find, self.at/'out', 'thought', self.run_of(arm='thought', change=thought))
        with self.assertRaises(FileExistsError):
            quiet(screen.find, self.at/'out', 'thought', self.run_of(arm='thought'))

    def test_mark(self):
        asked = [dict(label=x) for x in 'a'*31 + 'b']
        for name, said in dict(nearest='a'*32, five='b'*32, svm='a'*20 + 'c'*12, once='c'*3 + 'a'*28 + 'b').items():
            (self.at/f'out/{name}.json').write_text(''.join(json.dumps(x) + '\n' for x in said))
        out = json.loads(quiet(screen.mark, asked, self.at/'out', ['once']))
        self.assertEqual((out['right'], out['next']), (dict(nearest=31, five=1, svm=20, once=29), 'stop'))
        self.assertEqual(out['against_the_free_rivals']['once'], dict(nearest=dict(repairs=1, regressions=3), five=dict(repairs=28, regressions=0), svm=dict(repairs=12, regressions=3)))
        (self.at/'out/nearest.json').write_text(''.join(json.dumps(x) + '\n' for x in 'a'*29 + 'ccc'))
        self.assertEqual(json.loads(quiet(screen.mark, asked, self.at/'out', []))['next'], 'go on')
        (self.at/'out/nearest.json').write_text(''.join(json.dumps(x) + '\n' for x in 'a'*30 + 'cc'))
        self.assertEqual(json.loads(quiet(screen.mark, asked, self.at/'out', []))['next'], 'stop')

    def test_only_the_split_of_the_count(self):
        (self.at/'parts.json').write_text('{}')
        for command, more in (('prepare', []), ('reduced', ['r', 's']), ('full', ['r']), ('mark', [])):
            with self.assertRaises(SystemExit):
                screen.main(command, self.at/'parts.json', self.at/'new', *more)
        self.assertFalse((self.at/'new').exists())


@unittest.skipUnless(find_spec('numpy'), 'numpy is missing')
class States(Folder):
    def test_fits(self):
        import numpy as np
        r = np.random.default_rng(1)
        centre = r.normal(size=(6, 24))
        kind = r.integers(0, 6, 2532)
        cloud = (centre[kind] + r.normal(size=(2532, 24))*.45).astype('float32')
        ids, labels = [f'item-{n}' for n in range(32)] + [f'fit-{n}' for n in range(2500)], ['abcdef'[k] for k in kind]
        (self.at/'out').mkdir()
        runs = []
        for n in range(3):
            (self.at/f'out/states-{n}.jsonl').write_text(''.join(json.dumps(dict(id=i, text='t')) + '\n' for i in ids[n*1000:(n + 1)*1000]))
            run = self.at/f'run-{n}'
            run.mkdir()
            np.save(run/'states.npy', cloud[n*1000:(n + 1)*1000])
            (run/'receipt.json').write_text(json.dumps(dict(arm='states', data=screen.digest(self.at/f'out/states-{n}.jsonl'), states=screen.digest(run/'states.npy'), read_alone=7, read_ns=10**9)))
            runs.append(run)
        fitting, asked = [dict(label=x) for x in labels[32:]], [dict(label=None)]*32
        fit = lambda size, runs: quiet(screen.fit, fitting, asked, self.at/'out', runs, size)
        for size, mine, known, inner in (('reduced', runs[:2], 1968, 400), ('full', runs, 2500, 1000)):
            shown = json.loads(fit(size, mine[::-1]).splitlines()[0])
            self.assertEqual((shown['fitted_on'], shown['labels_among_them'], shown['read_alone'], shown['read_seconds']), (known, 6, 7*len(mine), len(mine)))
            said, how = screen.ridge(cloud[32:32 + known], labels[32:32 + known], cloud[:32], inner)
            self.assertEqual((screen.lines(self.at/f'out/{size}.json'), shown['right_of_the_inner_part']), (said, how['right_of_the_inner_part']))
            self.assertGreater(sum(a == b for a, b in zip(said, labels)), 28)
        for size, wrong in (('reduced', runs), ('reduced', runs[1:]), ('reduced', runs[:1]), ('full', runs[:2]), ('full', [runs[0], runs[0], runs[1]]), ('full', [*runs, runs[1]])):
            with self.assertRaises(SystemExit):
                fit(size, wrong)
        np.save(runs[0]/'states.npy', cloud[:1000]*2)
        with self.assertRaises(SystemExit):
            fit('reduced', runs[:2])

    def test_the_inner_part_alone_chooses(self):
        """Labels of the last `inner` messages are what the penalty is chosen by, and all of them count."""
        import numpy as np
        r = np.random.default_rng(3)
        x, y = r.normal(size=(1968, 6)), r.integers(0, 3, 1968)
        x[np.arange(1968), y] += 3
        self.assertGreater(min(screen.ridge(x, ['abc'[k] for k in y], x[:1], 400)[1]['right_of_the_inner_part']), 300)
        y[-400:] = (y[-400:] + 1) % 3  # wrong exactly there
        right = screen.ridge(x, ['abc'[k] for k in y], x[:1], 400)[1]['right_of_the_inner_part']
        self.assertLess(max(right), 40)

    def test_ridge(self):
        """The same labels as a fit with a free constant, which is what taking the means out amounts to."""
        import numpy as np
        r = np.random.default_rng(2)
        x, y, new = r.normal(size=(1200, 8)) + 2, r.choice(3, 1200, p=[.6, .3, .1]), r.normal(size=(2000, 8)) + 2  # far from the origin, and uneven labels
        x[np.arange(1200), y] += 1
        said, how = screen.ridge(x*r.uniform(1, 9, (1200, 1)), ['abc'[k] for k in y], new*3, 1000)
        self.assertEqual(len(how['right_of_the_inner_part']), 4)
        x, new = (z/np.linalg.norm(z, axis=1, keepdims=True) for z in (x, new))
        size = how['chosen']*((x - x.mean(0))**2).sum(1).mean()
        full = np.c_[x, np.ones(1200)]
        with np.errstate(all='ignore'):
            w = np.linalg.solve(full.T @ full + size*np.diag([1]*8 + [0]), full.T @ np.eye(3)[y])
            self.assertTrue(said == ['abc'[k] for k in (np.c_[new, np.ones(2000)] @ w).argmax(1)])  # without a comparison of 2,000 lines, which takes minutes


FAKE = '''
import json, sys, torch, cpu, generate, intent_read as r, quick, shared, think
from pathlib import Path
from tokenizers import Tokenizer
tok = Tokenizer.from_file(sys.argv[1])
special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT, quick.STOP)]
opener, end, reply, text, stop = special
seven, word = tok.encode('7', add_special_tokens=False).ids[0], tok.encode('so', add_special_tokens=False).ids[0]
class Model:
    """Starts a thought if it may, thinks `long` words, answers 7 and stops. It counts what it reads.
    Each reading also picks experts twice, by scores that depend on the token, so that shared.warm has picks to hand out and to compare."""
    def __init__(self, long): self.long, self.read_tokens, self.picked, self.said = long, 0, 0, {}
    def read(self, ids, cache=None):
        self.read_tokens += len(ids)
        for visit in (1, 2):
            picks = cpu.t.argsort(torch.sin(torch.tensor(ids)[:, None]*visit*(1 + torch.arange(128))), descending=True, stable=True)[:, :8]
            assert picks.shape == (len(ids), 8)
            self.picked += len(picks)
        self.lanes = [0] if cache is None or cache.select is not None else cache.live.tolist()
        return torch.tensor([[float(i)] for i in ids])
    def top(self, h):
        out = []
        for lane, t in zip(self.lanes, h[:, 0].int().tolist()):
            if t in (reply, opener): self.said[lane] = 0
            if t == word: self.said[lane] += 1
            out.append(opener if t == reply else word if t == opener or t == word and self.said[lane] < self.long else end if t == word else seven if t == text else stop)
        return out
real = shared.warm
def warm(model, shelf, batch):  # the real check. What it reads besides the opening is a check's cost, so the count starts anew after it
    gap = real(model, shelf, batch)
    assert model.picked == 2*model.read_tokens > 2*sum(len(ids) for _, ids in batch)
    model.read_tokens = shelf.read_tokens
    return gap
shared.warm = warm
rows = [json.loads(x) for x in open(sys.argv[2])]
rows = [dict(id=f"{x['id']}-{n}", text=x['text']) for n in range(4) for x in rows]
for arm, long in (('once', 3), ('thought', 3), ('thought', 5000)):
    out = Path(f'{arm}-{long}'); out.mkdir()
    model, ready = Model(long), r.prompts(tok, rows, arm)
    found = r.answers(model, tok, special, ready, arm, out)
    got = [json.loads(x) for x in open(out/'answers.jsonl')]
    print(json.dumps(dict(arm=arm, long=long, found=found, read=model.read_tokens, total=sum(len(p) for _, p in ready), answers=sorted({x['answer'] for x in got}), n=len(got),
                          think=[list(x) for x in sorted({(x['think']['started'], x['think']['closed'], x['think']['tokens'], x['ended']) for x in got})])))
out = Path('states'); out.mkdir()
ready = r.prompts(tok, rows, 'states')
print(json.dumps(dict(arm='states', found=r.states(Model(1), ready, out), total=sum(len(p) for _, p in ready), last=ready[0][1][-1] == reply, kept=__import__('numpy').load('states/states.npy')[:, 0].tolist() == [reply]*len(ready))))

# The whole of execute(), with stand-ins for loading Inkling and for the checks that need its weights.
from types import SimpleNamespace as N
torch.set_num_threads(6)
r.cpu.guard = lambda gb: None
r.passes.Folded = lambda root: N_model
r.quick.every = lambda layers: 'weights'
r.shared.qualify = lambda model, tok, rows: dict(rows=len(rows))
r.generate.past_window = lambda model, tok, rows: 0.
for name in ('practice_hard.jsonl', 'practice.jsonl'):
    Path(name).write_text('{}\\n{}\\n')
for arm, file in (('once', 'questions'), ('thought', 'questions'), ('states', 'states-0')):
    N_model = Model(3)
    N_model.layers = None
    r.execute(N(arm=arm, output=Path('run-' + arm), questions=Path(f'p/{file}.jsonl'), count=False))
'''


@unittest.skipUnless(TOKENIZER and find_spec('torch'), "needs Inkling's tokenizer and torch")
class Reader(Folder):
    def setUp(self):
        super().setUp()
        (self.at/'model').mkdir()
        shutil.copy(TOKENIZER, self.at/'model/tokenizer.json')
        self.pins = dict(reversed(x.split()) for x in (HERE/'INTENT-PINS.sha256').read_text().splitlines())
        for path in HERE.parent.rglob('*.py'):
            if path.name in self.pins and sha256(path.read_bytes()).hexdigest() == self.pins[path.name]:
                shutil.copy(path, self.at/path.name)
        (self.at/'stub.c').write_text('void expert(void){}\n')  # a stand-in: the real one holds Inkling's experts, which these tests never call
        subprocess.run(['cc', '-shared', '-o', 'expert.so', 'stub.c'], cwd=self.at, check=True)
        fitting, asked = made_up.parts()
        near = screen.nearest
        screen.nearest = lambda known, new: [[n, n + 7, n + 14, n + 21, n + 30] for n in range(len(new))]  # so that this needs no scikit-learn
        try:
            quiet(screen.prepare, fitting, asked, self.at/'p', rivals=False)
        finally:
            screen.nearest = near

    def test_every_reader_file_is_there(self):
        self.assertFalse([n for n in self.pins if n.endswith('.py') and not (self.at/n).exists()])

    def test_the_count(self):
        for arm, name in (('once', 'questions'), ('thought', 'questions'), ('states', 'states-0')):
            said = subprocess.run([sys.executable, '-B', 'intent_read.py', arm, 'none', f'p/{name}.jsonl', '--count'], cwd=self.at, env=os.environ | dict(MODEL=str(self.at/'model')), capture_output=True, text=True)
            self.assertEqual(said.returncode, 0, said.stderr[-500:])
            print(said.stdout.strip())
        self.assertFalse((self.at/'none').exists())

    def test_with_a_made_up_reader(self):
        (self.at/'fake.py').write_text(FAKE)
        said = subprocess.run([sys.executable, '-B', 'fake.py', str(TOKENIZER), 'p/questions.jsonl'], cwd=self.at, env=os.environ | dict(MODEL=str(self.at/'model')), capture_output=True, text=True)
        self.assertEqual(said.returncode, 0, said.stderr[-1500:])
        once, short, long, states = [json.loads(x) for x in said.stdout.splitlines() if x.startswith('{')]
        self.assertEqual([x['answers'] for x in (once, short, long)], [['7']]*3)
        self.assertEqual([x['think'] for x in (once, short, long)], [[[False, False, 0, True]], [[True, True, 3, True]], [[True, False, 600, True]]])
        for x in (once, short, long):
            self.assertEqual((x['n'], x['found']['read_once'] + x['found']['read_alone'] + x['found']['steps']), (16, x['read']))  # every token read is charged
            self.assertEqual(16*x['found']['read_once'] + x['found']['read_alone'], x['total'])
        self.assertEqual((states['found']['read_alone'], states['last'], states['kept']), (states['total'], True, True))
        for arm in ('once', 'thought'):  # whole runs, as screen.py takes them
            shown = json.loads(quiet(screen.find, self.at/'p', arm, self.at/f'run-{arm}').splitlines()[0])
            self.assertEqual((shown['usable'], shown['thoughts'], shown['cut_thoughts']), (4, 4*(arm == 'thought'), 0))
            self.assertEqual(screen.lines(self.at/f'p/{arm}.json'), [sorted(made_up.SOLVED)[6]]*4)
        receipt = json.loads((self.at/'run-states/receipt.json').read_text())
        self.assertEqual((receipt['arm'], receipt['count'], receipt['data'], receipt['states']), ('states', 40, screen.digest(self.at/'p/states-0.jsonl'), screen.digest(self.at/'run-states/states.npy')))


class Pins(unittest.TestCase):
    def test_the_pins(self):
        read = lambda p: dict(reversed(x.split()) for x in p.read_text().splitlines())
        before = {n: h for n, h in read(HERE.parent/'kits/KIT-PINS.sha256').items() if not n.startswith('kit_read')}
        self.assertEqual(read(HERE/'INTENT-PINS.sha256'), before | {n: sha256((HERE/n).read_bytes()).hexdigest() for n in ('intent_read.py', 'intent_read.sh')})

    def test_the_prompt(self):
        text = (HERE/'prompt.txt').read_text()
        self.assertTrue(text.isascii() and '<|' not in text and all(text.count('{' + x + '}') == 1 for x in ('intents', 'solved', 'message')))


class Start(Folder):
    """intent_read.sh with stand-ins for the programs that it starts, as in ../kits/test_screen.py. The one for python3 does what the file `plan` says."""

    def setUp(self):
        super().setUp()
        (self.at/'bin').mkdir()
        shutil.copy(HERE/'intent_read.sh', self.at)
        for f in ('data', 'asked'):
            (self.at/f).write_text('x')
        (self.at/'plan').write_text('exit 0')
        for name, does in {'systemd-run': 'echo "$@" > unit\nwhile test "$1" != bash; do case $1 in --setenv=*) export "${1#--setenv=}";; esac; shift; done\nexec "$@"',
                           'python3': 'echo "$@" >> calls\n. ./plan', 'pgrep': 'test -e busy', 'timeout': 'echo "$1" > most; shift; exec "$@"'}.items():
            (self.at/'bin'/name).write_text('#!/bin/bash\n' + does + '\n')
            (self.at/'bin'/name).chmod(0o755)
        self.memory(90)
        (self.at/'INTENT-PINS.sha256').write_text(sha256(b'x').hexdigest() + '  data\n')

    def memory(self, gb):
        (self.at/'meminfo').write_text(f'MemAvailable: {gb*10**9//1024} kB\n')

    def start(self, *args):
        env = os.environ | dict(PATH=f"{self.at/'bin'}:{os.environ['PATH']}", MODEL='/m', MEMINFO=str(self.at/'meminfo'), TICK='.05')
        return subprocess.Popen(['bash', str(self.at/'intent_read.sh'), *(args or ('read', 'once', 'test', 'asked'))], cwd=self.at, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def text(self, name):
        file = self.at/name
        return file.read_text() if file.exists() else ''

    def test_each_arm_runs_once(self):
        for arm, most in (('once', '45m'), ('thought', '120m'), ('states', '90m')):
            self.assertEqual(self.start('read', arm, arm, 'asked').wait(20), 0)
            self.assertEqual((self.text(arm + '.status'), self.text('calls').splitlines()[-1], self.text('most')), ('0\n', f'-Bu intent_read.py {arm} {arm} {self.at}/asked', most + '\n'))
        self.assertIn('MemoryMax=50G', self.text('unit'))
        self.assertIn(f'[run-contract] run_name=tri1-intents-once pairs_input_spec={self.at}/asked ', self.text('once.log'))
        self.assertEqual(self.start('read', 'once', 'once', 'asked').wait(20), 8)

    def test_a_failure_is_reported(self):
        (self.at/'plan').write_text('exit 3')
        self.assertEqual((self.start().wait(20), self.text('test.status')), (3, '3\n'))

    def test_count_starts_no_unit(self):
        self.assertEqual(self.start('count', 'once', 'asked').wait(20), 0)
        self.assertEqual((self.text('calls'), self.text('unit')), ('-B intent_read.py once none asked --count\n', ''))

    def test_refuses(self):
        for args in (('read', 'once', '../x', 'asked'), ('read', 'once', 'test'), ('read', 'twice', 'test', 'asked'), ('read', 'once', 'test', 'nothing')):
            self.assertEqual(self.start(*args).wait(20), 2)
        (self.at/'busy').write_text('')
        self.assertEqual(self.start().wait(20), 8)
        (self.at/'busy').unlink()
        self.memory(79)
        self.assertEqual(self.start().wait(20), 8)
        self.memory(90)
        (self.at/'data').write_text('y')
        self.assertEqual(self.start().wait(20), 9)
        self.assertEqual((self.text('calls'), self.text('unit'), self.text('test.status')), ('', '', ''))

    def test_stops_when_memory_runs_out(self):
        (self.at/'plan').write_text('exec sleep 15')
        job = self.start()
        while not self.text('calls'):
            time.sleep(.05)
        self.memory(20)
        self.assertEqual((job.wait(10), self.text('test.status')), (143, '143\n'))
        self.assertIn('stopped: under 30 GB', self.text('test.log'))


if __name__ == '__main__':
    unittest.main()
