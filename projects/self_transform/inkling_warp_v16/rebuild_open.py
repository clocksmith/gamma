"""Rebuild the fictional development data and rejudge the frozen rule solver."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import shutil

from chronology import digest, prepare
from reconcile import reconcile
from score import read, score, compact
from ordinary_eval import run

ROOT=Path(__file__).resolve().parent
ART=ROOT/'receipts'
RULE='f5cebf6756b37116b1e1e4c0b63f1fcc2f7eb53ed2e9f48fe3e0b327962e3650'
STREAM='d87a3374332ebf857cdfcfa08e14ee7801774d9a943e0f0bf506b6bbb0dbad83'
KEY='1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779'


def rebuild(dest):
    assert not dest.exists()
    with TemporaryDirectory() as work:
        path=Path(work)
        source=ART/'open'
        agreement=path/'agreement.json'
        reconcile(source,source/'resolver',agreement)
        assert digest(agreement.read_bytes())=='500e6002cf5732241a4565df5efb3c582b40f12d28577b9310b5e3c15d81ce75'
        prepare(ROOT/'jobs.json',source/'author/items.json',agreement,dest)
    for name,h in [('stream',STREAM),('truth',KEY)]:
        assert digest((dest/(name+'.json')).read_bytes())==h
    shutil.copyfile(ART/'text/retrieval.json',dest/'retrieval.json')
    feedback=[{k:r[k] for k in ('job','text','after')} for r in read(dest/'stream.json') if 'after' in r]
    assert len(feedback)==320
    provided=(json.dumps(feedback,indent=1,ensure_ascii=False)+'\n').encode()
    assert digest(provided)=='9f8d6d1ccdf6920ee51bdaed70f91787746e71cec642a7567b0497a7dd8f2e05'


def ordinary(folder):
    saved=ART/'ordinary'
    with TemporaryDirectory() as work:
        out=Path(work)/'trial'
        run(folder/'stream.json',out,RULE)
        answers=(out/'predictions.json').read_bytes()
        assert answers==(saved/'predictions.json').read_bytes()
        report=score(read(folder/'truth.json'),read(out/'predictions.json'))
        assert (compact(report)+'\n').encode()==(saved/'grade.json').read_bytes()
        for n in ('ledger','again'):
            ledger=read(saved/(n+'.json'))
            assert ledger['predictions']==digest(answers) and ledger['solver_hash']==RULE
            assert len(ledger['wall_ns'])==480 and all(t>0 for t in ledger['wall_ns'])
            assert sum(ledger['wall_ns'][320:])==ledger['final_ns']
        grade=report['arms']['rule']
        assert all(q['n']==8 for q in grade['jobs'].values())
        print('rule control',grade['joint'],grade['first'],grade['second'])


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path,nargs='?')
    args=parser.parse_args()
    with TemporaryDirectory() as scratch:
        dest=args.out or Path(scratch)/'items'
        rebuild(dest)
        ordinary(dest)
