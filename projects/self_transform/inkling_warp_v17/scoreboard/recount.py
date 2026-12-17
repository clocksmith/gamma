"""Offline replay from pinned open development artifacts. Requires no model or service."""
import subprocess,sys,json,statistics
from pathlib import Path
from tempfile import TemporaryDirectory
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[:0]=[str(ROOT/'assessment'),str(ROOT/'practice'),str(ROOT/'runner')]
from publish import unpack,manifest,rebuild,check
from collect import collect
from replay import check as recheck
from prepare import read,save,digest,canonical
from contrast import METHODS
from grade import grade
from fallback import build


def launch(*parts):
    subprocess.run([sys.executable,'-B',*parts],check=True)


def replay(source):
    with TemporaryDirectory() as temp:
        block=Path(temp)
        data=block/'corpus'
        results=block/'records'
        inputs=block/'book'
        rebuild(source/'decisions.zip',data)
        stream=data/'stream'
        unpack(source/'readers.zip',manifest(source/'readers.sha256'),results)
        unpack(source/'inputs.zip',manifest(source/'inputs.sha256'),inputs)
        recheck(inputs/'evidence/main-inputs',source,'main-')
        launch(ROOT/'ordinary/replay.py',stream,block/'program')
        code=results/'evidence/code'
        assert (block/'program/answers.json').read_bytes()==(code/'answers.json').read_bytes()
        packet=collect(source,inputs/'peer/inputs.json',results/'train',code,False)
        f=block/'predictions.json'
        assert save(f,packet)==digest((source/'predictions.json').read_bytes())
        supplement=source/'fallback.json'
        build(source,block/'program',block/'run.json')
        original=read(supplement)
        fresh=read(block/'run.json')
        assert original['answers']==fresh['answers']
        for name,x in original['ledger'].items():
            assert x.keys()==fresh['ledger'][name].keys()
            for k,v in x.items():
                if k in ['selection_ns','source_ns','start_and_checks_ns']:
                    assert min(v,fresh['ledger'][name][k])>0
                else:assert v==fresh['ledger'][name][k]
        assert all(digest((source/f).read_bytes())==sha for f,sha in manifest(source/'FILED.sha256').items())
        raw=block/'raw.json'
        launch(ROOT/'runner/contrast.py',source,raw,'--feedback',stream/'feedback.json','--later',stream/'later.json')
        assert raw.read_bytes()==(source/'contrast.json').read_bytes()
        out=grade(stream,f,supplement)
        assert canonical(out)==(source/'results.json').read_bytes()
        direct=read(raw)['scores']
        for k in METHODS:
            for phase in ('early','later','all'):
                x=out['total'if phase=='all'else phase][k]
                y=direct[phase][k]
                assert all(x[field]==y[field]for field in ('total','A','B','exact','agree','differ'))
                assert x['families']==y['jobs']
        print('Primitive runs, learned choices, code, hybrid, larger model and all 55 scores agree.')


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    replay(Path(sys.argv[1]) if len(sys.argv)>1 else HERE)
