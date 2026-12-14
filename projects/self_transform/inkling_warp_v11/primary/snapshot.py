"""Verify the primary-only snapshot on the development inputs without training or a model."""
from pathlib import Path
import json,os,sys,tempfile
from contextlib import contextmanager
from first import report,collect,primary_roster,d
from replay_score import same

STAGES=('signed','coupling','query')

def read(path):
    return d.decode(path.read_text())

@contextmanager
def cd(path):
    here=Path.cwd()
    try:
        os.chdir(path)
        yield
    finally:os.chdir(here)

def scores(task,base):
    duel=base/'duel'
    signed=base/'signed'
    folder=base/task
    first=folder/'primary'
    verdict=read(first/'verdict.json')
    if task=='signed':
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            for path in (duel/'panels.json',signed/'retain.json',signed/'runs'):
                (p/path.name).symlink_to(path)
            (p/'primary').mkdir()
            with cd(p):ledger=collect(duel,p)
            # The stack records a tuple of digest lists. JSON serializes this pair as a list.
            ledger['stack']['start']=list(ledger['stack']['start'])
            same(ledger,read(first/'ledger.json'))
            for f in ('predictions.jsonl','retention.jsonl'):
                assert (p/'primary'/f).read_bytes()==(first/f).read_bytes()
    here=[base/k for k in STAGES[:STAGES.index(task)+1]]
    same(report(task,duel,*here),verdict)
    with primary_roster():
        print('> Initial comparison with the 512-byte Walsh program. The 1,024 and 2,048 byte widths were excluded from this interim roster. [Schedule](../primary/PLAN.md).\n')
        if task=='signed':
            from table_signed import present
            present(verdict,read(first/'ledger.json'))
        else:
            from table_cs import show
            from table_query import table
            rows={g:read(folder/'runs'/(g+'.receipt.json')) for g in d.GROUPS}
            (show if task=='coupling' else table)(verdict,rows)
if __name__=='__main__':scores(sys.argv[1],Path(__file__).resolve().parents[1])
