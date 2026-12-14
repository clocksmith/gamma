"""Check the two representations, exact source digests and every size of input."""
import itertools,sys,json,math
from pathlib import Path
HERE=Path(__file__).resolve().parent

def check(host):
    ids=json.loads((HERE/'../narrow_merge/direct.json').read_bytes())['roots']
    worst=0.
    total=0
    need={'apple':('arm64',0,1),'amd':('x86_64',512,6)}[host]
    for mode,rows in [('synthetic',['adversarial']),('real',['11','17','23'])]:
        z=json.loads((HERE/(mode+'-'+host+'.json')).read_bytes())
        assert (z['platform'],z['simd'],z['threads'])==need and z['real']==(mode=='real')
        assert z['comparisons']==40*len(rows) and len(z['revision'])==64
        assert len(z['products'])==2*len(rows)
        errors=[]
        for obs,(k,f) in zip(z['products'],itertools.product(rows,(False,True)),strict=True):
            assert obs['site']==k and obs['half'] is f and len(obs['root'])==64
            if mode=='real' and not f:assert obs['root']==ids[k]
            for v,(n,m) in zip(obs['records'],itertools.product(range(5),(1,3,8,13)),strict=True):
                r=max(0,n*4-3)
                assert (v['lanes'],v['programs'],v['rank'])==(m,n,r)
                assert v['packed']==(4*r*(3072+2304) if n>1 else 0)
                assert 0<=v['relative']<1.e-5 and len(v['sha'])==64
                errors.append(v['relative'])
        assert max(errors)==z['max_relative']
        total+=len(errors)
        worst=max(worst,max(errors))
    print(host,total,'products, largest relative error',worst)

if __name__=='__main__':check(sys.argv[1])
