"""Recheck all five runs and both removals per learning arm without a hidden answer key."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys,subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
V16=ROOT.parent/'inkling_warp_v16'
sys.path[:0]=[str(ROOT/'runner'),str(V16)]
from records import extract
from prepare import canonical
from contrast import compare,METHODS

def check(inputs,home,stem):
    toy=stem=='practice-'
    with TemporaryDirectory()as folder:
        for name in METHODS:
            run=Path(folder)/name
            extract(home/(stem+name+'.zip'),run)
            report=run.with_suffix('.json')
            args=[sys.executable,'-B',ROOT/'runner/recheck.py',run,inputs/name/'inputs.json',
                  ROOT/('practice' if toy else 'device')/(name+'.sha256'),report]
            if name not in ('alone','plain'):args+=['--alone',home/(stem+'alone.zip')]
            subprocess.run(args,check=True)
            assert report.read_bytes()==(run/'audit.json').read_bytes()
    return compare(home,stem,toy)

if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    _,cost=check(Path(sys.argv[1]),HERE,'practice-')
    assert canonical(dict(cost=cost))==(HERE/'costs.json').read_bytes()
    print('Five recordings, file histories and all survivor checks match.')
