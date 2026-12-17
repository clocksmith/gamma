"""Verify the published records from the original case sheets, without a model or network."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from publish import check,manifest,rebuild,unpack,read,digest
from recount import replay,launch

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent


def main(table,bridge,pair):
    check(table,manifest(table/'FILED.sha256'))
    check(pair,manifest(pair/'DATA.sha256'))
    assert (pair/'pair-a.json').read_bytes()==(pair/'pair-b.json').read_bytes()
    replay(table)
    with TemporaryDirectory() as tmp:
        scratch=Path(tmp)
        base=scratch/'corpus'
        rebuild(table/'decisions.zip',base)
        key=base/'stream/later.json'
        # The receiver had no copy of the training observations or example histories.
        traces=scratch/'traces'
        unpack(table/'readers.zip',manifest(table/'readers.sha256'),traces)
        for f,sha in manifest(bridge/'PEER.sha256').items():
            assert f in ('train/r4/fit/lessons.json','train/r4/after/advice.json','evidence/host-main.json')
            local=bridge/'host-main.json' if f.startswith('evidence')else traces/f
            assert digest(local.read_bytes())==sha
        assert len(manifest(bridge/'PEER.sha256'))==3
        fit=read(traces/'train/r4/fit/lessons.json')['results']['change8']
        inventory=read(bridge/'main.json')['registry']
        files=fit['files']
        assert len(files)==len(inventory)==20 and files.keys()==inventory.keys()
        for family,payloads in files.items():
            assert set(payloads)=={'A','B'}==set(inventory[family])
            for role,info in payloads.items():
                assert info['sha256']==inventory[family][role]['sha']
        launch(ROOT/'bridge/score_transfer.py',table,bridge,key,scratch/'copy.json')
        assert (scratch/'copy.json').read_bytes()==(bridge/'graded.json').read_bytes()
        launch(ROOT/'pairing/count.py',key,pair/'pair-a.json',table/'predictions.json',scratch/'rotations.json')
        assert (scratch/'rotations.json').read_bytes()==(pair/'counts.json').read_bytes()
        launch(HERE/'cards.py',table,scratch/'report.md')
        assert (scratch/'report.md').read_bytes()==(table/'TABLES.md').read_bytes()
        launch(HERE/'view/build.py',table,scratch/'review.html')
        assert digest((scratch/'review.html').read_bytes())==manifest(table/'VIEW.sha256')['projects.html']
    print('40 approvals, receiver decisions, removal checks, shifted labels, tables and page reproduced.')


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    if len(sys.argv)==1:main(HERE,ROOT/'bridge',ROOT/'pairing')
    else:main(*map(Path,sys.argv[1:]))
