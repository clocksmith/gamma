"""Numerical checks for the physical movement and quarter-turn questions."""
from pathlib import Path
import json,math

ROOT=Path('../inkling_warp_v11')
def read(folder,file):
    return json.loads((ROOT/folder/(file+'.json')).read_bytes())

def experiment_values():
    v=read('phase_bank','verdict')
    o=v['outcomes'];a=v['tests']
    assert a['all_verified'] and a['binary_feasible'] and a['movement'] and a['fidelity'] and not a['triple']
    assert all(len(q['rows'])==10 and not q['rejected'] for q in o.values())
    assert v['inputs']==49893544 and v['active_bytes']==1245708288
    d={'trialCount':sum(len(q['rows']) for q in o.values()),'trialTime':f"{o['5']['median']:.2f}",
       'trialRSS':f"{v['peak']/10**9:.3f}",'trialTable':f"{sum(v['decoders']['phase6']):,}"}
    for i,prefix in [(1,'xor'),(2,'shear'),(4,'linear'),(6,'direct'),(7,'free')]:
        parts=a['by_control'][str(i)]
        assert sorted(z['mask'] for z in parts)==list(range(1,8))
        for k,l in [('saving','N'),('displacement_ratio','D'),('error_ratio','E')]:
            vals=[q[k] for q in parts]
            def rnd(x):
                return f'{100*x:.2f}' if l=='N' else f'{x:.4f}'
            d[prefix+'Test'+l]=rnd(min(vals))+r'\ \mathrm{to}\ '+rnd(max(vals))
    assert max(m['saving'] for m in a['by_control']['7'])<0
    assert max(m['error_ratio'] for m in a['by_control']['4'])<.956
    stack=[]
    for k,title in [('4','Linear, six pairs'),('5','Phase, six pairs'),('6','Direct low bits'),('7','Linear, both axes')]:
        a=o[k]['rows'][2]
        assert a['mask']==7 and a['metrics']['framed']==50568074
        m=a['metrics']
        stack.append(f"{title} & {m['moves']:,} & {m['two']:,} & {m['displacement']:.5f} & {m['error']:.5f}"+r' \\')
    d['trialStack']='\n'.join(stack)
    g=read('phase_four','counts')
    lines=[]
    for row,p in zip(read('phase_four','classes'),read('phase_prices','profiles'),strict=True):
        t=row['t']
        denom=16*3**t*2**(4-t)
        group=[g[str(k)]['shapes'][str(t)]['1']['best'] for k in range(6)]
        best=list(map(min,zip(*group)))
        assert best==group[5] and p['t']==t and p['costs']['table']==row['bound']
        assert (best==row['bound'])==(t==2)
        assert len(row['code'])==row['points']==denom//16
        lines.append(' & '.join([str(t),f"{row['partitions']:,}",f"{denom:,}",str(best[0]),
                             str(row['bound'][0]),str(best[1]),str(row['bound'][1])])+r' \\')
    d['fourAxesTable']='\n'.join(lines)
    assert len(lines)==3 and p['wins']==1 and p['ties']==33 and p['behind']==47
    z=read('phase_shell','measured');x=z['actual']
    assert not x['rejected'] and not z['hundred_observed'] and not z['hundred_uniform']
    assert len(x['exp_bits'])==64 and x['slot']*64==202752 and x['words']==147456
    lines=[]
    for r in z['summary']:
        m=r['measure']
        assert r['tests']==4*r['states']==4<<r['bits']
        assert math.isclose(r['ratio'],m['phase'][0]/m['scalar'][0])
        lines.append(f"{r['bits']} & {m['phase'][0]:.6f} & {m['scalar'][0]:.6f} & {r['ratio']:.2f}"+r' \\')
    assert math.isclose(x['observed']['phase'][0]/x['ideal_sign'],x['empirical'])
    d.update(turnShellTable='\n'.join(lines),turnShellPoints=f"{x['distinct']:,}",
        turnShellRatio=f"{x['empirical']:.2f}",turnShellFree=f"{x['ideal_phase']/x['ideal_sign']:.2f}",
        turnShellTop=f"{max(v[1] for v in x['exp_bits']):,}")
    return d
