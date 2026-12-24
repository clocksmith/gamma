"""No model and no real answer. The recorder runs on the runner's own toy reader and has to write what the runner's own loop writes.

usage: RUNNER=.../tri1-gpu-runner/round2 PROJECT=.../projects/self_transform python3 -B -m unittest test_g1
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import time
import types
import unittest
from unittest import mock

import numpy as np

import draw
import read_g1
import rule
import signals

HERE, HOME = Path(__file__).resolve().parent, Path.home()/'deco-scratch'
RUNNER, PROJECT = Path(os.environ.get('RUNNER', HOME/'tri1-gpu-runner/round2')), Path(os.environ.get('PROJECT', HOME/'gamma-tri1/projects/self_transform'))
sys.path[:0] = [str(RUNNER), *(str(PROJECT/x) for x in ('wgsl', 'inkling_warp_v12/turns', 'inkling_warp_v14'))]
import torch  # noqa: E402
import test_shared as runner  # noqa: E402
with mock.patch.dict(sys.modules, shared=runner.shared, common=types.SimpleNamespace(check=runner.refuse, clock=lambda: 0, log=runner.note)):
    import record

OPENER, END, REPLY, TEXT, STOP = runner.SPECIAL
PIECES = {5: ' SELECT', 6: ' singer', 7: '(', 8: 'name', 9: ' FROM', 10: "'"}
TOK = types.SimpleNamespace(decode=lambda ids, skip_special_tokens: ''.join(PIECES.get(i, f'<{i}>') for i in ids))


class Toy(runner.Toy):
    """The runner's toy, which also makes three passes and 48 choices of experts out of its state, so that there is something to watch."""

    def __init__(self, seed):
        super().__init__(seed)
        self.head, self.d = self.out.T, {'model.norm.weight': torch.ones(128)}
        self.router = torch.randn(48, 128, 12, generator=torch.Generator().manual_seed(seed))

    def block(self, i, h, states, msg):
        return h

    def read(self, ids, cache=None):
        if cache is None and len(ids) > 1024:
            raise IndexError('without a cache the real reader has position weights for 1,024 tokens')
        h = super().read(ids, cache)
        for visit, i in enumerate([*range(6), *list(range(6, 18))*3, *range(18, 24)]):
            runner.shared.cpu.t.argsort(torch.sigmoid(h @ self.router[visit]), descending=True, stable=True)
            self.block(i, h*(1 + (visit - 17)/100), [], None)
        return h


def prompts(seed, count=5):
    make = torch.Generator().manual_seed(seed)
    ids = lambda n: torch.randint(5, 24, (n,), generator=make).tolist()
    one, two = ids(9), ids(6)
    ready = [(f'q{n}', (one if n % 2 else two) + ids(3 + n)) for n in range(count)]
    return ready, {i: int(i[1:]) % 2 for i, _ in ready}


def recorded(seed, most=12, question=()):
    model, (ready, group), watch = Toy(seed), prompts(seed), record.Watch()
    with watch.on(model):
        out = record.serve(model, watch, TOK, ready, runner.shared.Shelf(ready, group), (END, TEXT, STOP), 80, most, question, (6, 7))
    return model, ready, group, out


class Recorder(unittest.TestCase):
    def test_it_writes_what_the_runners_own_loop_writes(self):
        ended = set()
        for seed in range(12):
            model, ready, group, (mine, kept, cost) = recorded(seed)
            with tempfile.TemporaryDirectory() as folder, mock.patch.multiple(runner.generate, WINDOW=80, ANSWER=12):
                runner.shared.serve(model, TOK, ready, runner.shared.Shelf(ready, group), [-1, END, REPLY, TEXT, STOP], Path(folder))
                theirs = [json.loads(x) for x in (Path(folder)/'answers.jsonl').read_text().splitlines()]
            for a, b in zip(mine, theirs, strict=True):
                self.assertEqual([a[k] for k in ('id', 'answer', 'ended', 'answer_tokens', 'prompt_tokens')], [b[k] for k in ('id', 'answer', 'ended', 'answer_tokens', 'prompt_tokens')])
                ended.add(a['ended'])
            self.assertEqual(kept.shape, (5, 4, 4, 128))
        self.assertEqual(ended, {True, False})  # some answers ended and some were cut, so both ways out were compared

    def test_asking_afterwards_changes_no_answer_and_is_counted_apart(self):
        for seed in range(4):
            plain, asked = recorded(seed)[3], recorded(seed, question=(4, 3, 6, 1, 2, 3))[3]
            for a, b in zip(plain[0], asked[0], strict=True):
                self.assertEqual({k: v for k, v in a.items() if k not in ('sure', 'asked', 'seen')}, {k: v for k, v in b.items() if k not in ('sure', 'asked', 'seen')})
                self.assertEqual(a['seen'].keys(), b['seen'].keys())
                for k in a['seen']:  # another number of lanes rounds the last digits differently
                    np.testing.assert_allclose(a['seen'][k], b['seen'][k], atol=1e-3)
                self.assertEqual((a['sure'], a['asked'], b['asked']), (None, 0, 7))
                self.assertIsInstance(b['sure'], float)
            self.assertLess(float((plain[1] - asked[1]).abs().max()), 1e-3)

    def test_the_signals_are_those_of_a_whole_reading(self):
        model, ready, _, (mine, kept, _) = recorded(3)
        for (rid, ids), r in zip(ready, mine, strict=True):
            wrote = [int(t) for t in r['seen']['token']][:r['answer_tokens']]
            h = model.read([*ids, TEXT, *wrote])[len(ids):]
            logp = (30*torch.tanh((h @ model.out)/30)).log_softmax(1)
            n = len(r['seen']['token'])
            self.assertEqual(n, r['answer_tokens'] + r['ended'])
            want = logp[:n].gather(1, torch.tensor(r['seen']['token']).long()[:, None])[:, 0]
            self.assertLess(float((torch.tensor(r['seen']['logp']) - want).abs().max()), 1e-3)
            unit = torch.nn.functional.normalize(h, dim=1)
            row = kept[int(rid[1:])]
            for pool, state in ((0, unit[0]), (1, unit[n - 1]), (2, unit[:n].mean(0))):
                self.assertLess(float((row[pool, 3] - state).abs().max()), 2e-3)

    def test_the_model_is_as_before_when_the_watch_ends(self):
        model, watch = Toy(1), record.Watch()
        with watch.on(model):
            self.assertIn('block', vars(model))
        self.assertNotIn('block', vars(model))
        self.assertIs(runner.shared.cpu.t, torch)

    def test_a_second_reading_in_one_piece_agrees_and_a_planted_fault_does_not(self):
        for fault in (False, True):
            model, (ready, group), watch = Toy(3), prompts(3), record.Watch()
            with watch.on(model):
                found, states, _ = record.serve(model, watch, TOK, ready, runner.shared.Shelf(ready, group), (END, TEXT, STOP), 80, 12)
                if fault:
                    ready = [(i, [*ids[:-1], 5 + ids[-1] % 18]) for i, ids in ready]  # another last word than the one that was answered
                got = record.compare(model, watch, ready, found, states, TEXT)
            self.assertEqual(got['passed'], not fault, got)

    def test_names_are_told_from_sql(self):
        self.assertEqual([record.names(x) for x in (' SELECT', '(', ' T1', 'name', ' 3', ' =', ' where', "'")], [False, False, True, True, True, False, False, False])


class Rule(unittest.TestCase):
    """400 answers, two to a key query, on 20 databases."""
    wrong, queries, databases = np.ones(400, bool), np.arange(400)//2, np.array([f'd{n//2 % 20}' for n in range(400)])

    def marks(self, *spans):
        out = np.zeros(400, bool)
        for a, b in spans:
            out[a:b] = True
        return out

    def lead(self, new, rival, **how):
        return rule.claim(new, {'fitted': rival}, self.wrong, how.get('databases', self.databases), self.queries)

    def test_the_fresh_test_needs_fifteen(self):
        self.assertTrue(self.lead(self.marks((0, 115)), self.marks((0, 100)))['passed'])
        self.assertFalse(self.lead(self.marks((0, 114)), self.marks((0, 100)))['passed'])
        self.assertFalse(self.lead(self.marks((0, 100)), self.marks((0, 120)))['passed'])

    def test_the_coin_is_tossed_for_key_queries_and_not_for_answers(self):
        both = self.lead(self.marks((0, 40)), self.marks(*((200 + 2*n, 201 + 2*n) for n in range(20))))
        self.assertEqual((both['lead'], both['queries_for_new'], both['queries_for_rival']), (20, 20, 20))  # 40 answers of 20 queries against 20 of 20
        self.assertLess(rule.toss(40, 20), .05)
        self.assertGreater(both['luck'], .05)
        self.assertFalse(both['passed'])

    def test_a_lead_from_one_database_is_none(self):
        one = np.where(np.arange(400) < 30, 'x', self.databases)
        self.assertFalse(self.lead(self.marks((0, 30)), self.marks(), databases=one)['passed'])

    def test_the_lead_is_counted_against_the_rival_that_finds_most_on_the_fresh_answers(self):
        new = self.marks((0, 120))
        rivals = {'lucky single': self.marks((0, 90)), 'fitted': self.marks((0, 100)), 'words': self.marks((0, 110))}
        got = rule.claim(new, rivals, self.wrong, self.databases, self.queries)
        self.assertEqual((got['rival_is'], got['lead'], got['passed'], got['leads']), ('words', 10, False, {'lucky single': 30, 'fitted': 20, 'words': 10}))
        rivals['words'] = self.marks((0, 95))
        got = rule.claim(new, rivals, self.wrong, self.databases, self.queries)
        self.assertEqual((got['rival_is'], got['lead'], got['passed']), ('fitted', 20, True))

    def test_the_gate_needs_eight_over_the_strongest_and_enough_errors_and_no_coin(self):
        wrong = np.arange(400) < 60
        for new, rival, count, want in ((50, 42, 60, True), (50, 43, 60, False), (50, 42, 59, False)):
            got = rule.gate(self.marks((0, new)), {'a': self.marks((0, 10)), 'b': self.marks((0, rival))}, np.arange(400) < count)
            self.assertEqual((got['rival_is'], got['passed']), ('b', want), (new, rival, count))
        crossed = self.marks((0, 30), (40, 60)), self.marks((18, 60))  # 18 against 10: a coin does that too often to claim anything
        self.assertGreater(rule.toss(18, 10), .05)
        self.assertTrue(rule.gate(crossed[0], {'fitted': crossed[1]}, wrong)['passed'])

    def test_the_verdict_counts(self):
        rng = np.random.default_rng(0)
        ids, wrong = [f'{n:03d}' for n in range(400)], rng.random(400) < .3
        got = rule.claim(rule.reviewed(wrong + rng.normal(0, .1, 400), ids), {'fitted': rule.reviewed(rng.random(400), ids)}, wrong, self.databases, self.queries)
        self.assertTrue(got['passed'])
        for side in ('new', 'rival'):
            self.assertEqual(got[side]['found'] + got[side]['false_alarms'], 100)
            self.assertEqual(got[side]['found'] + got[side]['missed'], int(wrong.sum()))
        self.assertEqual(rule.reviewed(np.zeros(400), ids).nonzero()[0].tolist(), list(range(100)))
        with self.assertRaises(ValueError):
            rule.reviewed(np.full(400, np.nan), ids)


def made(seed, databases=20, queries=15, first=0, inside=0., hard=0., place=0., scores=.5, topic=0., wide=200):
    """Answers in two wordings of each key query. `inside` plants a sign of errors in the states that the scores of the tokens lack, `hard` makes some
    databases harder than others, `place` writes into the states which database it is, `scores` is how much the log-probabilities know, and `topic` makes questions on one of four
    subjects harder. The subject stands in the question's words and in the states."""
    rng, same = np.random.default_rng(seed), np.random.default_rng(99)
    axis, sites, level, subjects = same.normal(size=wide), same.normal(size=(databases, wide)), same.normal(size=databases), same.normal(size=(4, wide))
    rows, raw, wrong, groups = [], [], [], {}
    for d in range(databases):
        for q in range(first, first + queries):
            about = int(rng.integers(4))
            for w in range(2):
                bad, k = rng.random() < 1/(1 + np.exp(.9 - hard*level[d] - topic*(1 if about == 0 else -1))), int(rng.integers(12, 40))
                logp = -np.abs(rng.normal(0, np.exp(rng.normal(-1 + scores*bad, .6)), k))
                seen = dict(token=[5.]*k, logp=logp, margin=-1/(logp - .1), entropy=-logp, names=(rng.random(k) < .5).astype(float), same1=[1.]*k, same2=[1.]*k,
                            pass1=rng.normal(size=k), pass2=rng.normal(size=k), **{f'lead{j}': rng.random(k) for j in range(5)})
                rows.append(dict(id=f'd{d:02d}-{q:03d}-{w}', question=f'how many {["boats", "trees", "songs", "coins"][about]} {rng.integers(50)}?', answer='SELECT name FROM singer', ended=True, answer_tokens=k, prompt_tokens=900 + d, sure=float(rng.normal()),
                                 steps=k + 1, read_alone=17, asked=25, seen={a: list(map(float, b)) for a, b in seen.items()}))
                raw.append((rng.normal(size=(4, 4, wide)) + inside*bad*axis + place*sites[d] + bool(topic)*subjects[about]).astype(np.float16))
                wrong.append(bool(bad))
                groups[rows[-1]['id']] = [f'd{d:02d}', f'd{d:02d}|{q:03d}']
    return rows, np.array(raw), np.array(wrong), groups


def seal(out):
    """The receipt that record.py writes."""
    (out/'receipt.json').write_text(json.dumps({f.split('.')[0]: sha256((out/f).read_bytes()).hexdigest() for f in ('answers.jsonl', 'records.jsonl', 'states.f16')} | dict(count=len((out/'records.jsonl').read_text().splitlines()))))


def folder(root, name, **how):
    rows, raw, wrong, groups = made(**how)
    out = Path(root)/name
    out.mkdir()
    (out/'records.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
    (out/'answers.jsonl').write_text(''.join(json.dumps(dict(id=r['id'], answer=r['answer'])) + '\n' for r in rows))
    (out/'states.f16').write_bytes(raw.tobytes())
    seal(out)
    (out/'marks.json').write_text(json.dumps(dict(written={r['id']: not w for r, w in zip(rows, wrong)})))
    (out/'groups.json').write_text(json.dumps(groups))
    (out/'runs.json').write_text(json.dumps({r['id']: [0, 0] for r in rows}))
    return out


def two(root, dev=1, new=2, **how):
    """Both parts: the same databases, other key queries."""
    count = how.get('queries', 15)
    return folder(root, 'dev', seed=dev, **how), folder(root, 'new', seed=new, first=count, **how)


def locked(dev, new):
    """The order of the real run: the lists are locked while the marks do not exist yet."""
    marks = (new/'marks.json').read_text()
    (new/'marks.json').unlink()
    read_g1.lock([dev, new])
    (new/'marks.json').write_text(marks)
    return read_g1.stage('fresh', [dev, new])


def as_rows(rows, raw, wrong, groups, dead=()):
    return signals.Rows(np.array([signals.ordinary(x) for x in rows]), np.array([signals.inner(x) for x in rows]), raw[:, 0, 0].astype(float), np.array([f"{x['question']} ; {x['answer']}" for x in rows], object),
                        np.isin(np.arange(len(rows)), list(dead)), wrong, *(np.array([groups[x['id']][n] for x in rows]) for n in (0, 1)))


class Reading(unittest.TestCase):
    def test_a_planted_inner_signal_passes_and_none_does_not(self):
        for inside, want in ((.25, True), (0., False)):
            with tempfile.TemporaryDirectory() as root:
                dev, new = two(root, inside=inside)
                for got in (read_g1.stage('development', [dev]), locked(dev, new)):
                    self.assertEqual(got['verdict']['passed'], want, (inside, got))

    def test_the_new_score_does_not_lead_when_only_the_database_matters(self):
        """The states say which database it is, and nothing else tells right from wrong. The rival has to know that from the marks so far."""
        with tempfile.TemporaryDirectory() as root:
            dev, new = two(root, hard=2., place=1., scores=0.)
            for got in (read_g1.stage('development', [dev]), locked(dev, new)):
                found = {k: v['0.25'] for k, v in got['beside']['found'].items()}
                self.assertFalse(got['verdict']['passed'], got)
                self.assertLessEqual(got['verdict']['lead'], 5, found)
                blind = max(found[k] for k in signals.SIMPLE)  # confidence without the marks so far
                self.assertGreater(found['new'], blind + rule.LEAD, found)  # so without the history this would have looked like a lead
                self.assertNotIn('wrong so far on its database', got['new_databases']['found'])
                self.assertLess(abs(got['new_databases']['lead']), 25, got['new_databases'])  # nothing carries over to a new database, for or against
                self.assertAlmostEqual(got['new_databases']['auc']['new'], .5, delta=.06)

    def test_the_new_score_does_not_lead_when_the_words_say_as_much_as_the_states(self):
        """Questions on one subject are often wrong. The states show the subject, but so do the question's own words."""
        with tempfile.TemporaryDirectory() as root:
            dev, new = two(root, topic=1.2, scores=0.)
            for got in (read_g1.stage('development', [dev]), locked(dev, new)):
                found = {k: v['0.25'] for k, v in got['beside']['found'].items()}
                self.assertFalse(got['verdict']['passed'], got)
                self.assertGreater(found['new'], found['fitted'] + rule.LEAD, found)  # so without the words as a rival this would have looked like a lead
            self.assertIn('words', got['verdict']['leads'])

    def test_every_score_puts_a_query_that_fails_or_returns_nothing_first(self):
        old, new = made(1, 6, 12, hard=1.), made(2, 6, 12, first=12)
        gone = {3, 40, 41, 77}
        for by in ('query', 'database'):
            for name, score in signals.score(as_rows(*old, dead={5, 6, 7}), as_rows(*new, dead=gone), by).items():
                self.assertEqual(set(np.argsort(-score)[:4].tolist()), gone, name)

    def test_the_rivals_are_the_ones_that_the_plan_names(self):
        rows = as_rows(*made(1, 6, 12))
        self.assertEqual(set(read_g1.rivals(signals.score(rows, rows))), {'fitted', 'words', 'log-probability and the past', 'wrong so far on its database', 'mean log-probability', 'sum of log-probabilities',
                                                                         'lowest log-probability', 'lowest margin', 'lowest log-probability of a name', 'asked itself', 'length'})
        for name, use in signals.FITS.items():
            self.assertTrue(name == 'new' or not {'inner', 'states'} & set(use), name)
            self.assertTrue(name == 'log-probability and the past' or set(use) <= set(signals.FITS['new']), name)  # so only the inside can make the new score lead

    def test_the_past_never_holds_the_scored_answer_or_its_other_wording(self):
        r = as_rows(*made(1, hard=1.))
        wrong = r.wrong
        for by, kept in (('query', True), ('database', False)):
            for a, b in signals.parts(r, by, 10):
                self.assertFalse(set(r.query[a]) & set(r.query[b]))
                self.assertEqual(bool(set(r.database[a]) & set(r.database[b])), kept)
                self.assertEqual(set(r.database[b]) <= set(r.database[a]), kept)  # each database has answers on both sides, or on one alone
        a, b = signals.parts(r, 'query', 10)[0]
        d = r.database[b][0]
        mine = [n for n in a if r.database[n] == d]
        self.assertAlmostEqual(signals.past(r.at(a), r.database[b])[0], float(signals.odds((wrong[mine].sum() + 5*wrong[a].mean())/(len(mine) + 5))))
        self.assertAlmostEqual(signals.past(r.at(a), ['nowhere'])[0], float(signals.odds(wrong[a].mean())))

    def test_the_lists_are_locked_before_the_marks_and_cannot_change_after(self):
        with tempfile.TemporaryDirectory() as root:
            dev, new = two(root, queries=8)
            with self.assertRaisesRegex(ValueError, 'marked already'):
                read_g1.lock([dev, new])
            locked(dev, new)
            lists = json.loads((new/'lists.json').read_text())
            (new/'lists.json').write_text(json.dumps(lists | dict(new=lists['new'][1:])))
            with self.assertRaisesRegex(ValueError, 'not the lists'):
                read_g1.stage('fresh', [dev, new])
            (new/'marks.json').unlink()
            with self.assertRaises(FileExistsError):
                read_g1.lock([dev, new])

    def test_a_shared_key_query_a_new_database_or_a_missing_mark_stops_it(self):
        with tempfile.TemporaryDirectory() as root:
            dev, new = two(root, queries=8)
            groups = json.loads((new/'groups.json').read_text())
            for wrong in (['d00', 'd00|000'], ['elsewhere', 'elsewhere|001']):
                (new/'groups.json').write_text(json.dumps(groups | {'d00-008-0': wrong}))
                with self.assertRaisesRegex(ValueError, 'both sides'):
                    read_g1.stage('fresh', [dev, new])
            marks = json.loads((dev/'marks.json').read_text())
            marks['written'].pop('d00-000-0')
            (dev/'marks.json').write_text(json.dumps(marks))
            with self.assertRaisesRegex(ValueError, 'differ'):
                read_g1.stage('development', [dev])

    def test_the_rival_chosen_on_development_goes_on_beside_the_two_fits(self):
        with tempfile.TemporaryDirectory() as root:
            dev, new = two(root, queries=8)
            a, b = read_g1.stage('development', [dev])['verdict'], locked(dev, new)
            self.assertEqual(set(b['verdict']['leads']), {a['rival_is'], 'fitted', 'words'})
            self.assertEqual(set(json.loads((new/'lists.json').read_text())), {'new', a['rival_is'], 'fitted', 'words'})
            found = {k: b['beside']['found'][k]['0.25'] for k in b['verdict']['leads']}
            self.assertEqual(b['verdict']['rival']['found'], max(found.values()))

    def test_files_that_are_not_the_receipts_or_a_dead_query_marked_right_stop_it(self):
        with tempfile.TemporaryDirectory() as root:
            dev = folder(root, 'dev', seed=1, queries=8)
            kept = {f: (dev/f).read_bytes() for f in ('answers.jsonl', 'records.jsonl', 'states.f16', 'marks.json')}
            for f in ('answers.jsonl', 'records.jsonl', 'states.f16'):
                (dev/f).write_bytes(kept[f] + b' ')
                with self.assertRaisesRegex(ValueError, 'receipt'):
                    read_g1.load(dev)
                (dev/f).write_bytes(kept[f])
            (dev/'answers.jsonl').write_bytes(kept['answers.jsonl'].replace(b'SELECT name', b'SELECT nome', 1))
            seal(dev)
            with self.assertRaisesRegex(ValueError, 'not the recorded ones'):
                read_g1.load(dev)
            (dev/'answers.jsonl').write_bytes(kept['answers.jsonl'])
            seal(dev)
            read_g1.load(dev)
            runs, marks = json.loads((dev/'runs.json').read_text()), json.loads(kept['marks.json'])['written']
            (dev/'runs.json').write_text(json.dumps(runs | {next(i for i in marks if marks[i]): [0, 1]}))
            with self.assertRaisesRegex(ValueError, 'marked right'):
                read_g1.load(dev)

    def test_the_columns_are_the_ones_that_the_names_say(self):
        row = made(1, 1, 1)[0][0]
        got, seen = signals.ordinary(row), row['seen']
        self.assertEqual(len(got), 19 + len(signals.SHAPE))
        named = [a for a, b in zip(seen['logp'], seen['names']) if b]
        want = {0: np.mean(seen['logp']), 1: np.sum(seen['logp']), 2: min(seen['logp']), 4: min(seen['margin']), 8: min(named), 15: row['sure'], 17: np.log1p(row['answer_tokens'])}
        for at, value in want.items():
            self.assertAlmostEqual(got[at], value)
        self.assertEqual({at for at, _ in signals.SIMPLE.values()}, set(want))


class Runs(unittest.TestCase):
    def test_it_takes_the_query_that_the_grader_takes_and_needs_no_key(self):
        sys.path.append(str(PROJECT/'lora_function/quick/sql'))
        import sqlite3
        import grade
        import runs
        with tempfile.TemporaryDirectory() as root:
            file = Path(root)/'x.sqlite'
            con = sqlite3.connect(file)
            con.executescript("create table t (a int); insert into t values (1);")
            con.close()
            for said, want in {'SELECT a FROM t': [0, 0], 'SELECT a FROM t WHERE a = 2;': [0, 1], 'SELECT b FROM t': [1, 0], 'no query': [1, 0], '': [1, 0],
                               'With this, select it: SELECT a FROM t': [0, 0]}.items():
                self.assertEqual(runs.outcome(file, said, grade), want, said)
                self.assertEqual(grade.mark(file, 'SELECT a FROM t', said)['right'], want == [0, 0], said)


class Draw(unittest.TestCase):
    def test_queries_that_read_the_same_tables_and_return_the_same_rows_are_one(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as root:
            file = Path(root)/'x.sqlite'
            con = sqlite3.connect(file)
            con.executescript('create table t (a, b); insert into t values (1, 2), (3, 4), (5, 2); create table u (a, b); insert into u values (1, 2), (3, 4), (5, 2);')
            con.close()

            def rows(file, sql):
                con = sqlite3.connect(file)
                try:
                    return con.execute(sql).fetchall()
                finally:
                    con.close()
            name = lambda sql: draw.outcome(file, sql, rows)
            same = 'SELECT a FROM t WHERE b = 2', 'SELECT T1.a FROM t AS T1 WHERE T1.b < 3 ORDER BY a DESC', 'SELECT a FROM T WHERE b IN (SELECT min(b) FROM t)'
            self.assertEqual(len({name(q) for q in same}), 1)
            self.assertEqual(name('SELECT a, b FROM t'), name('SELECT b, a FROM t'))
            self.assertEqual(len({name(q) for q in (same[0], 'SELECT a FROM u WHERE b = 2', 'SELECT a FROM t', 'SELECT b FROM t WHERE b = 2')}), 4)
            self.assertEqual([name(q) for q in ('SELECT c FROM t', 'SELECT a FROM t WHERE a = 9', 'nonsense')], [None]*3)
            asked = [dict(id=f'x{n}', db_id='x', tables='', question=f'q{n}', query=same[n] if n < 3 else f'SELECT a + {n} FROM t') for n in range(40)]
            out, groups, _ = draw.split(asked, result=lambda r: name(r['query']))
            self.assertEqual(sum(map(len, out.values())), 38 + 1)  # 38 key queries, one of them with three questions, of which two are asked
            self.assertEqual(len({groups[f'x{n}'][1] for n in range(3) if f'x{n}' in groups}), 1)
            self.assertEqual(len({part for part, rows in out.items() for r in rows if r['id'] in ('x0', 'x1', 'x2')}), 1)

    def rows(self):
        return [dict(id=f't{d}-{n}', db_id=f'd{d:02d}', tables='x'*(5000 if d == 7 else 10), question=f'q{n}?', query=f'SELECT {n // 2} FROM t{" " * (n % 2)};') for d in range(40) for n in range(60 + d)]

    def test_the_parts_share_databases_and_no_key_query(self):
        rows = self.rows()
        out, groups, left = draw.split(rows, {'d03'}, {'t30-0', 't39-12'}, lambda r: None if r['query'].split()[1] == '5' else draw.plain(r['query']))
        dev, new = ({groups[r['id']][1] for r in out[k]} for k in ('development', 'fresh'))
        self.assertFalse(dev & new)
        self.assertEqual(*({r['db_id'] for r in out[k]} for k in ('development', 'fresh')))
        have = sorted(((60 + d + 1)//2 - 1 - (d in (30, 39)) for d in range(40) if d not in (3, 7)), reverse=True)[:36]  # without query 5, and one more in two
        self.assertEqual((len({r['db_id'] for r in out['fresh']}), len(dev), len(new)), (36, *[sum(min(24, n//2) for n in have)]*2))
        self.assertFalse({'d03', 'd07'} & {r['db_id'] for part in out.values() for r in part})
        keys = {(r['db_id'], draw.plain(r['query'])) for part in out.values() for r in part}
        self.assertFalse({k for k in keys if k[1] == 'select5fromt'})
        self.assertTrue({'d30', 'd39'} <= {d for d, _ in keys})
        self.assertFalse({('d39', 'select6fromt'), ('d30', 'select0fromt')} & keys)  # both wordings of a query that round 2 shows are gone
        self.assertEqual(left['shown_in_round_2'], 4)
        of = {k: {(r['db_id'], draw.plain(r['query'])) for r in out[k]} for k in out}
        self.assertFalse(of['development'] & of['fresh'])
        self.assertEqual(draw.split(rows[::-1], {'d03'}, {'t30-0', 't39-12'}, lambda r: None if r['query'].split()[1] == '5' else draw.plain(r['query'])), (out, groups, left))

    def test_the_same_words_are_asked_once(self):
        rows = [dict(id=f'x{n}', db_id='a', tables='', question='Same words?' if n < 2 else f'q{n}', query=f'SELECT {n}') for n in range(40)]
        out, _, left = draw.split(rows)
        self.assertEqual(left['same_words'], 1)
        self.assertEqual(sum(map(len, out.values())), 38)


class Bytes:
    """A tokenizer with one token for each byte and each of the template's marks."""
    marks = ['<|content_thinking|>', '<|end_message|>', '<|message_model|>', '<|content_text|>', '<|content_model_end_sampling|>', '<|message_user|>', '<|message_system|>']

    def token_to_id(self, word):
        return self.marks.index(word)

    def encode(self, words, add_special_tokens):
        cut = re.split('(' + '|'.join(map(re.escape, self.marks)) + ')', words)
        return types.SimpleNamespace(ids=[{'Yes': 263, 'No': 264}[words]] if words in ('Yes', 'No') else [i for part in cut for i in ([self.marks.index(part)] if part in self.marks else [7 + b for b in part.encode()])])

    def decode(self, ids, skip_special_tokens):
        return b''.join(self.marks[i].encode() if i < 7 else bytes([i - 7]) if i < 263 else b'?' for i in ids).decode(errors='replace')


class Whole(unittest.TestCase):
    def test_the_practice_run_from_the_prompts_to_the_receipt(self):
        """record.execute with quick.py's own prompts, the made-up practice questions and the toy in the model's place."""
        import practice
        sha = lambda f: sha256(Path(f).read_bytes()).hexdigest()

        class Model(Toy):
            def __init__(self, root):
                runner.Toy.__init__(self, 5, words=270)
                self.out[:, runner.OPENER] = 0
                self.head, self.d = self.out.T, {'model.norm.weight': torch.ones(128)}
                self.router = torch.randn(48, 128, 12, generator=torch.Generator().manual_seed(5))
        with tempfile.TemporaryDirectory() as root, mock.patch.object(sys, 'argv', ['', f'{root}/made']):
            practice.main('The form.')
            root, made = Path(root), Path(root)/'made'
            (root/'tokenizer.json').write_text('{}')
            marks = dict(zip(('THINK', 'END', 'MODEL', 'TEXT'), Bytes.marks))
            stubs = dict(cpu=types.SimpleNamespace(guard=lambda gib: self.assertGreater(gib, 55), PIN='pin'), passes=types.SimpleNamespace(Folded=Model), think=types.SimpleNamespace(**marks), adapter=types.ModuleType('adapter'),
                         cost=types.SimpleNamespace(marks=None, rotation=None), inkling=types.SimpleNamespace(TOKENIZER=sha(root/'tokenizer.json')), generate=runner.generate, shared=runner.shared,
                         common=types.SimpleNamespace(check=runner.refuse, clock=lambda: 0, log=runner.note, sha=sha, write=lambda f, x: Path(f).write_text(json.dumps(x))),
                         tokenizers=types.SimpleNamespace(Tokenizer=types.SimpleNamespace(from_file=lambda f: Bytes())))
            (root/'practice_hard.jsonl').write_text('{}\n{}\n')
            args = types.SimpleNamespace(output=root/'out', requests=made/'practice-requests.jsonl', examples=made/'practice-examples.jsonl', answer=20, lanes=12, again=True, device='cpu', saved=None, gigabytes=34, count=False)
            here, threads = os.getcwd(), torch.get_num_threads()
            os.chdir(root)
            torch.set_num_threads(6)
            try:
                with mock.patch.dict(sys.modules, stubs), mock.patch.dict(os.environ, MODEL=str(root)), mock.patch.object(runner.shared, 'qualify', lambda *a: {}), mock.patch('builtins.print') as said:
                    sys.modules.pop('quick', None)
                    import quick
                    self.assertEqual(Path(quick.__file__).parent, RUNNER)
                    record.execute(types.SimpleNamespace(**vars(args) | dict(count=True)))
                    self.assertFalse((root/'out').exists())
                    self.assertRegex(' '.join(map(str, said.call_args.args)), r'largest memory in GB \d+\.\d')  # what g1.sh reads
                    with mock.patch.object(quick, 'engine', lambda: {}):
                        record.execute(args)
            finally:
                os.chdir(here)
                torch.set_num_threads(threads)
                sys.modules.pop('quick', None)
            rows, receipt = [json.loads(x) for x in (root/'out/records.jsonl').read_text().splitlines()], json.loads((root/'out/receipt.json').read_text())
            key = {json.loads(x)['id'] for x in (made/'practice-key.jsonl').read_text().splitlines()}
            self.assertEqual(({r['id'] for r in rows}, len(rows)), (key, 16))
            self.assertIn('How many pilots are there?', [r['question'] for r in rows])
            self.assertGreater(max(r['prompt_tokens'] for r in rows), 1100)
            with self.assertRaises(IndexError):  # so the toy would have stopped a second reading without the long cache
                Model(root).read([9]*1025)
            self.assertTrue(len(receipt['again']) == 2 and all(b['passed'] and b['same_token'] == 1 for b in receipt['again']), receipt['again'])
            self.assertEqual((root/'out/states.f16').stat().st_size, 16*16*128*2)
            for f, x in dict(groups=json.loads((made/'practice-groups.json').read_text()), runs={i: [0, 0] for i in key}, marks=dict(written=dict.fromkeys(key, True))).items():
                (root/f'out/{f}.json').write_text(json.dumps(x))
            ids, got, _ = read_g1.load(root/'out')  # the reader takes the recorder's own files and receipt
            self.assertEqual((set(ids), len(got), len(set(got.database)), len(set(got.query))), (key, 16, 4, 16))


class Launch(unittest.TestCase):
    """g1.sh with a stand-in for python3, so no model."""

    def run_it(self, free, seconds=0, spoil=False, twice=False, most=38.5):
        import subprocess
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            (root/'bin').mkdir()
            shutil.copy(HERE/'g1.sh', root)
            for f in ('record.py', 'quick.py', 'shared.py', 'expert.so', 'development-requests.jsonl', 'examples.jsonl'):
                (root/f).write_text(f)
            hashes = lambda: ''.join(f'{sha256((root/f).read_bytes()).hexdigest()}  {f}\n' for f in ('g1.sh', 'record.py', 'quick.py', 'shared.py', 'expert.so', 'development-requests.jsonl', 'examples.jsonl'))
            (root/'PINS.sha256').write_text(hashes())
            if spoil:
                (root/'shared.py').write_text('changed')
            (root/'bin/python3').write_text(f'#!/bin/bash\ncase "$*" in *--count*) echo "largest memory in GB {most} x";; *) echo "asked $*"; mkdir development; exec sleep {seconds};; esac\n')
            (root/'bin/sha256sum').write_text('#!/bin/bash\nexec shasum -a 256 "${@/--quiet/-s}"\n')
            for f in ('python3', 'sha256sum'):
                (root/'bin'/f).chmod(0o755)
            (root/'meminfo').write_text(f'MemAvailable: {free*1000000000 // 1024} kB\n')
            env = os.environ | dict(PATH=f'{root/"bin"}:{os.environ["PATH"]}', MODEL='x', MEMINFO=str(root/'meminfo'), TICK='1')
            job = subprocess.Popen(['bash', str(root/'g1.sh'), 'development'], env=env, stdout=subprocess.PIPE, text=True)
            if seconds:
                time.sleep(2)
                (root/'meminfo').write_text(f'MemAvailable: {29*1000000000 // 1024} kB\n')
            try:
                job.communicate(timeout=5 if free < 70 else 30)
            except subprocess.TimeoutExpired:  # it waits for memory
                job.kill()
                job.communicate()
                return None, (root/'development.log').read_text(), None
            again = subprocess.run(['bash', str(root/'g1.sh'), 'development'], env=env, capture_output=True, text=True) if twice else None
            return (root/'development.status').read_text().strip(), (root/'development.log').read_text(), again

    def test_a_run_ends_with_status_0_and_will_not_start_again(self):
        status, said, again = self.run_it(100, twice=True)
        self.assertEqual(status, '0')
        self.assertIn('[run-contract] run_name=development pairs_input_spec=development-requests.jsonl', said)
        self.assertIn('asked -Bu record.py development development-requests.jsonl examples.jsonl --answer 200 --lanes 12\n', said)
        self.assertNotEqual(again.returncode, 0)
        self.assertIn('exists', again.stdout)

    def test_a_changed_file_stops_it_before_the_model(self):
        status, said, _ = self.run_it(100, spoil=True)
        self.assertEqual(status, '9')
        self.assertNotIn('asked', said)

    def test_it_waits_for_its_memory_and_for_what_the_reader_itself_wants(self):
        for most, free, need, starts in ((20.0, 65, 66, False), (20.0, 67, 66, True), (34.8, 69, 70, False), (39.6, 74, 75, False), (39.6, 76, 75, True)):
            status, said, _ = self.run_it(free, most=most)
            self.assertIn(f'waits for {need} GB', said)
            self.assertEqual((status, 'asked' in said), ('0', True) if starts else (None, False), (most, free))

    def test_the_steps_neither_mark_nor_read_the_practice_run(self):
        import subprocess
        with tempfile.TemporaryDirectory() as root:
            shutil.copy(HERE/'steps.sh', root)
            for step in ('mark', 'read', 'read nothing', 'mark nothing'):
                got = subprocess.run(['bash', f'{root}/steps.sh', *(step.split() if ' ' in step else (step, 'practice'))], env=os.environ | dict(SUBY='nowhere.invalid', JUPITER='nowhere.invalid'), capture_output=True, text=True)
                self.assertNotEqual(got.returncode, 0)
                self.assertRegex(got.stdout, 'practice')
            self.assertEqual([f.name for f in Path(root).iterdir()], ['steps.sh'])

    def test_it_stops_itself_when_memory_runs_low(self):
        status, said, _ = self.run_it(100, seconds=60)
        self.assertNotIn(status, ('0', '9'))
        self.assertIn('stopped: under 30 GB available', said)


if __name__ == '__main__':
    unittest.main()
