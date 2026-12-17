"""Exercise the checker on the earlier practice run. No hardware claims from this test."""
from pathlib import Path
from unittest.mock import patch
from copy import deepcopy
import sys
import validate as v


def test(receipts,practice):
    # Both jobs introduced two distinct pairs. The proposed policy must admit both in that order.
    records=v.load(practice/'events.jsonl')
    assert records[0]['source']=='f490ae16ee70e59c9ec84ad3ca51e4b094cbf372b054960b729bc658e1e00339'
    def fake(path):
        if path.name=='events.jsonl':return records
        return original(path)
    original=v.load
    with patch.object(v,'WORKER',records[0]['source']),patch.object(v,'load',fake):
        for r in records:
            if r['event']=='feedback':
                r['decision']=None if r['label'] is None else dict(novel=True,error=r['changed'],keep=True)
        outcome=v.verify(receipts,practice,quick=True)
        assert outcome['selection']==dict(corrections=2,first_pair=4,both=2)
        assert outcome['feedback_exact']==2
        def reject():
            try:v.verify(receipts,practice,quick=True)
            except AssertionError:return
            raise AssertionError('unexpectedly accepted a damaged observation')
        for name,field,to in [('feedback','decision',dict(novel=False,error=False,keep=False)),
                              ('feedback','library',1),('predicted','upload',1),('predicted','prefix','1'*64),
                              ('reimport','count',1),('restored','history','0'*64)]:
            row=next(r for r in records if r['event']==name)
            saved=deepcopy(row[field])
            row[field]=to
            reject()
            row[field]=saved
        assert v.verify(receipts,practice,quick=True)==outcome
    print('Checked the two-job replay and rejected six damaged fields.')


if __name__=='__main__':test(*map(Path,sys.argv[1:]))
