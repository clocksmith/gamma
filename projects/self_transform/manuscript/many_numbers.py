"""Cross-check the complete group comparison against actual Inkling workloads."""
import json
from pathlib import Path

ROOT=Path('../inkling_warp_v11')
def get(d,f):
    return json.loads((ROOT/d/(f+'.json')).read_bytes())


def many_values():
    c=get('phase_groups','verdict')
    m=get('phase_groups','enumeration')
    x=get('phase_groups','extensions')
    full=get('phase_groups','physical')
    records=get('phase_many','verdict')
    price=get('phase_prices','profiles')
    old=get('phase_four','counts')
    fourth=get('phase_fourth','fourth')
    assert len(x[-1]['tables'])==len(m['groups'])==14 and len(x[-1]['from_parent'])==184
    assert c['center']==23 and c['center_strict'] and c['strict_both']
    assert full['eligible'] and not full['pass_single'] and not full['pass_free']
    assert records['all_fit'] and records['equal_fit'] and fourth['pass_size']
    assert sum((not v['strict']) for v in c['uniform'])==1
    for j,rec in enumerate(c['uniform'],2):
        prev=[old[str(k)]['shapes'][str(j)]['1']['best'] for k in range(6)]
        assert rec['t']==j and rec['free']['best']==list(map(min,zip(*prev)))
        assert rec['joint']==price[j-2]['costs']['table']
    n=81
    b=(ROOT/'phase_groups/all4.bin').read_bytes()
    low=bytes(map(min,zip(*(b[i:i+n] for i in range(0,len(b),2*n+1)))))
    q=list(zip(bytes.fromhex(price[-1]['price']),low,strict=True))
    assert len(q)==81 and [i for i,e in enumerate(q) if e[0]<e[1]]==[40]
    assert sum(u==v for u,v in q)==33
    assert records['inactive_negative_zero_sites']==9 and records['inactive_negative_zero_words']==12
    assert records['length']==fourth['total']==71500900
    assert len(full['rows'])==len(records['rows'])==15
    rows=[]
    for a,r in zip(records['rows'],full['rows'],strict=True):
        state=a['state']
        assert state==r['mask'] and a['phase']==r['phase'] and r['single']<=a['group']
        assert r['free']<r['phase']<r['single']
        assert r['diff_single']==r['single']-r['phase']
        assert (r['diff_single']<16*10**6)==(state==1)
        assert a['origin']+records['length']+4080*133==a['allocated']
        if state in (1,2,4,8,7,14,15):
            name=''.join(q for j,q in enumerate('ABCD') if state>>j&1)
            f=lambda s:f'{r[s]/16/10**6:.3f}'
            rows.append(f"{name} & {a['origin']:,} & {a['spare']:,} & "+
                        ' & '.join(map(f,['phase','single','free','diff_single']))+r' \\')
    return dict(manyTable='\n'.join(rows),manySize=f"{records['length']:,}",
        manyExtensions=str(len(x[-1]['from_parent'])),manyGroups=str(len(m['groups'])),
        manyWords=f"{fourth['words']:,}",manyFrames=f"{fourth['strips']*133:,}",
        manyFloor=f"{min(r['spare'] for r in records['rows']):,}")
