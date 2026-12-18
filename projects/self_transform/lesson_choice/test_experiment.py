"""End-to-end fabricated votes. No evaluation dataset, weight files or inference."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import assess
from book import remove, restore, run
from context import get, requests
from lessons import series, by_job
from make_reader import build
from common import compact, sha, write


def cases(root, phase):
    parent = root/'mock'
    evaluation = phase == 'evaluation'
    original = parent/('test' if evaluation else 'teach')
    (original/'local').mkdir(parents=True)
    (original/'peer').mkdir()
    dest = root/phase
    out = dest/'out'
    out.mkdir(parents=True)
    seq = series(phase)
    jobs = by_job(seq)
    support, key = {}, {}
    future, plain, data, peer = [], [], [], []
    for rid in seq:
        j = rid[:3]
        i = jobs[j].index(rid)
        row = dict(id=rid, question='Allow?', item=f'item {i % 4} in {j}')
        data.append(row)
        gap = -1. if i % 3 == 1 else 1.
        key[rid] = 'Yes'
        plain.append(dict(id=rid, gap=gap, prompt_sha='mock', tokens=4))
        peer.append(dict(id=rid, vote=1))
        if i < 6:
            support.setdefault(j, []).append(dict(id=rid, item=row['item'], gap=gap, label='Yes'))
        else:
            future.append(row)
    for path, records in [(original/'local/local.jsonl', plain), (original/'peer/calls.jsonl', peer),
                          (original.with_suffix('.jsonl'), data)]:
        path.write_text(''.join(map(compact, records)))
    write(original.with_suffix('.json'), key)
    if not evaluation:
        write(parent/'model.json', dict(cal=[0, 1]))
    write(original/'verified.json', {'synthetic': True})
    write(dest/'support.json', support)
    write(dest/'requests.json', future)
    (dest/'INPUTS.sha256').write_text('synthetic')
    meta = dict(model='fake', expert='fake', tokenizer='fake', torch='fake')
    write(original/'local/receipt.json', meta)
    probes = []
    for row, _, details, *_ in requests(phase, support, future):
        j = row['id'][:3]
        # The first half of jobs benefit from corrections. The others prefer confirmations.
        gap = 2 if (list(jobs).index(j) < 10) == (details['lessons'][0] == jobs[j][4]) else -2
        probes.append(dict(**details, gap=gap, tokens=5, forward_ns=1, render_ns=1, encode_ns=1))
    (out/'probes.jsonl').write_text(''.join(map(compact, probes)))
    controls = [next(p for p in plain if p['id'] == r['id']) for r in (future[0], future[-1])]
    write(out/'receipt.json', dict(**meta, phase=phase, probes=sha(out/'probes.jsonl'),
          support=sha(dest/'support.json'), requests=sha(dest/'requests.json'),
          original=controls, repeated=controls, rows=len(probes), tokens=len(probes)*5,
          reader='4bcd182953fa3f1f45121875f6881a2df20f399eb106c3ee575c48646da468b4'))
    write(out/'ledger.json', dict(worker=sha(assess.HERE/'WORKER.sha256'), data=sha(dest/'INPUTS.sha256'),
          verified=sha(original/'verified.json'), receipt=sha(out/'receipt.json')))


class TestStudy(unittest.TestCase):
    def test_isolated(self):
        with TemporaryDirectory() as work:
            root = Path(work)
            with patch.object(assess, 'ORIGINAL', root/'mock'):
                cases(root, 'teaching')
                cases(root, 'evaluation')
                model, policies, before, _ = assess.learn(root, True)
                t = root/'teaching'
                self.assertEqual(before, get(t/'b-choices.json'))
                write(t/'strategy.json', model)
                write(t/'policy.json', policies)
                summary = assess.summarize(root, 'teaching')
                self.assertTrue(summary['continue_to_C'])
                self.assertEqual(summary['overall']['room'], 60)
                write(t/'report.json', summary)
                self.assertEqual(run(t)['AB']['removals'], 20)
                e = root/'evaluation'
                write(e/'strategy.json', model)
                policies = assess.select(e)
                write(e/'policy.json', policies)
                self.assertFalse(assess.summarize(root, 'evaluation')['screen'])
                self.assertEqual(run(e)['all']['requests'], 120)
                # Neither a changed future message nor a changed result enters the selector.
                (e/'requests.json').write_text('[]')
                (e/'out/probes.jsonl').write_text('[]')
                self.assertEqual(assess.select(e), policies)
                with self.assertRaises(ValueError):
                    assess.summarize(root, 'evaluation')

    def test_stale_file(self):
        with TemporaryDirectory() as work:
            path = Path(work)/'state'
            path.write_bytes(b'first')
            digest = sha(path)
            with self.assertRaises(ValueError):
                remove(path, 'wrong')
            self.assertEqual(path.read_bytes(), b'first')
            remove(path, digest)
            with self.assertRaises(ValueError):
                restore(path, b'unrelated', digest)
            self.assertFalse(path.exists())
            restore(path, b'first', digest)
            with self.assertRaises(ValueError):
                restore(path, b'first', digest)

    def test_bounds(self):
        with TemporaryDirectory() as work:
            src = assess.HERE.parent/'inkling_cpu_v1/cpu.py'
            path = Path(work)/'wide.py'
            build(src, path)
            self.assertEqual(path.read_bytes().replace(b'len(ids) <= 512', b'len(ids) <= 128'),
                             src.read_bytes())
            with self.assertRaises(ValueError):
                build(path, Path(work)/'other.py')
