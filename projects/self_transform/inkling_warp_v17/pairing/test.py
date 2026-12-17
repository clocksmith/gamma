"""Practice and intervention checks before any real scores."""
import sys
from pathlib import Path
from collections import Counter
from tempfile import TemporaryDirectory
from probe import arrange,run,KINDS
from count import analyze,detail
from prepare import read,digest

def verify(path,h):
    a=[dict(id=i,after=x)for i,x in enumerate(['01','11','10','10']*4)]
    for k in range(16):
        b=arrange(a,k)
        assert [w['id']for w in b]==list(range(16))
        assert [w['after']for w in b]==[a[(i+k)%16]['after']for i in range(16)]
    assert arrange(arrange(a,'swap'),'swap')==a
    req={'p01-01':'10','p01-02':'01','p02-01':'11','p02-02':'00'}
    changed=dict(zip(req,['01','00','11','01'],strict=True))
    result=detail(req,changed,req)
    assert result['exact']==1 and result['collapsed']==result['reverse']==1
    assert result['changed']==3 and result['changed_conflict']==2
    synthetic=dict(modal=req,n=2,methods={'terminal':{
        i:dict(bytes=12,answers=v)for i,v in zip(('0','1','swap'),(req,changed,req),strict=True)}})
    comp=analyze(req,synthetic)['paired']['terminal']
    assert comp['wins']==2 and comp['ties']==comp['losses']==0
    assert comp['exact']==[1,1,1] and comp['family_numerators']=={'p01':2,'p02':1}
    with TemporaryDirectory()as q:
        for k in 'ab':
            out=Path(q)/k
            run(path,h,out,Path(q)/(k+'.clock'))
            assert digest(out.read_bytes())=='f5bf435c1e33cd512768aac919d9ec245bf17e23259f9e4fc1e9dabf9c6c4690'
            assert set(read(out)['methods'])==set(KINDS)

if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    verify(*map(Path,sys.argv[1:3]))
