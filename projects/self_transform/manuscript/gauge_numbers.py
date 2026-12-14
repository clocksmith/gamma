"""Independently reconstruct native rank-axis capacities and the measured lifecycle."""
from pathlib import Path
import json,math

def gauge_values():
    root=Path('../inkling_warp_v11/native_gauge')
    def read(name):return json.loads((root/name).read_bytes())
    v=read('verdict.json')
    info=read('measured/source.json')
    p=read('measured/projections.json')
    r=32
    assert len(p)==120 and all(q['rank']==r and q['compiled']==q['ordinary'] for q in p)
    sizes=[math.prod(n**f for n,f in q['hist']) for q in p]
    bits=(math.prod(sizes)-1).bit_length()
    assert v['index_bits']==bits and v['packed']==(bits+7)//8
    capacity={'fixed_turns':4**(r//2),'perm':math.factorial(r),'turn':math.factorial(r)*2**(r-1)}
    for arm,c in capacity.items():
        assert v['capacity'][arm]['sites']==sum(x<=c for x in sizes)
        assert math.prod(sizes)<=c**len(p)
    rows=[]
    for k,label in [('external','Separate index'),('perm','Reordering'),('turn','Quarter turns'),('dyadic','Dyadic scales')]:
        obs=read('measured/'+k+'.json')
        if 'rejected' in obs:
            assert k=='dyadic'
            continue
        assert obs['initial']==obs['restored'] and len(obs['active'])==len(p)
        assert [q[0] for q in obs['initial']]==[i['initial'] for i in p]
        assert [q[0] for q in obs['active']]==[i['ordinary'] for i in p]
        assert obs['install']['side_bytes']==(v['packed'] if k=='external' else 0)
        x=v['results'][k]
        assert math.isclose(obs['install']['elapsed_s']+obs['undo']['elapsed_s'],x['elapsed'])
        rows.append(f"{label} & {x['side']} & {x['changed_factors']} & {x['install']:.1f} & {x['undo']:.1f} "+r'\\')
    assert v['results']['perm']['product']==1 and v["results"]["turn"]["product"]==0
    assert round(read("measured/perm.json")["ordinary_product"]["max_difference"]*1e21,2)==3.39
    assert v['tests']['install'] and not v['tests']['signs']
    return dict(gsBits=f"{bits:,}",gsBytes=f"{v['packed']:,}",gsFactors=f"{info['factor_bytes']:,}",
        gsWord=f"{info['projections']//2:,}",gsAlone=v['capacity']['turn']['sites'],
        gsLocal=v['capacity']['perm']['sites'],gsRows='\n'.join(rows),
        gsBad=f"{sum(q['miss_sub'] for q in p):,}",gsNear=f"{sum(q['miss_snap'] for q in p):,}")
