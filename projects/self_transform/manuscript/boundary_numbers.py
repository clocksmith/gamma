"""Separate storage precision, active rendering and behavior."""
import math
from contrast_numbers import get


def precision_intervals():
    stress=get('stress/trials.json')
    r=get('range/verdict.json')
    products=get('range/product.json')
    assert products['products']==343 and products['unequal_diagonals']==252
    assert stress['patterns']==32768 and max(stress['maxima'].values())==19/32
    tiny=stress['tiny']['23']
    assert tiny==dict(nonzero=26622,total=26624) and stress['tiny']['16']==dict(nonzero=28414,total=28416)
    assert all(v['unsafe'][0]==['00000000','30800000','3c800000','3c800000'] for v in stress['boundaries'])
    trials=stress['trials']
    assert len(trials)==24 and all(t['centers']==223 for t in trials)
    refused=sum(t['worst'][1] for t in trials)
    assert refused==638952 and sum(t['worst'][2] for t in trials)==24
    assert sum(t['hidden'] for t in trials)==sum(t['peel_rejections'] for t in trials)==675888
    assert r['bounds']['all']<1.465 and r['bounds']['fractional']<.845
    lines=[]
    for width,cap in ((7,'1/64'),(3,'1/4'),(1,'1')):
        a=r['adverse'][str(width)]
        assert a['scalar']['nonzero_center']<2**23/512 and a['scalar']['source']==32768
        count=a['maximizers']
        assert count==a['stacked']['extreme'][1] and a['stacked']['moderate']==[393216,319488]
        lines.append(f"{width} & {cap} & {a['scalar']['swaps']:,} & {count:,} & {a['stacked']['extreme'][0]:,}"+r' \\')
    return dict(gsGuard='\n'.join(lines),gsTiny=f"{tiny['nonzero']:,}",gsWorst=f"{refused:,}")


def carry_effects():
    c=get('carry/verdict.json')
    s=get('carry/stress.json')
    other=get('carry/controls.json')
    assert c['passes'] and c['payload']==12276 and c['sha']==get('generation/functions-run/closing.json')['root']
    assert s['stress']['cases']==5815080 and min(s['stress']['signs'])>0 and s['stress']['n']==12*32306
    assert sum(q['transitions'] for q in c['checks'].values())==138
    assert sum(q['peels'] for q in c['checks'].values())==18
    lines=[]
    for name,title in (('learned','Fitted'),('mixed','One large shift'),('heavy','Three large moves')):
        record=c['scores'][name]
        old=record['results']
        parts=other['tests'][name]['sites'].values()
        assert sum(record['classes'][1:])==6929
        invalid=any('misses' in x['7'] for x in parts)
        assert invalid==('refused' in old['swap7'])
        direct='3' if invalid else '7'
        def error(key):return math.sqrt(math.fsum(x[key]['error'] for x in parts)/record['energy'])
        assert math.isclose(error('band'),error('unit'))
        assert error('band')<old['tags']['relative']<old[record['best']]['relative']
        cells=(old[record['best']]['relative'],old['tags']['relative'],error(direct),error('band'))
        lines.append(title+' & '+str(record['lowered'])+' & '+' & '.join(f'{x*1.e6:.3f}' for x in cells)+r' \\')
    return dict(gsTagTest='\n'.join(lines))


def micro_effects():
    doc=get('micro/micro-judgment.json')
    tokens=get('micro/entry_tokens.json')
    model=get('generation/functions-run/closing.json')
    assert doc['full']==model['whole'] and doc['sites']==model['root'] and not doc['passes'] and not doc['both']
    arms=doc['arms']
    assert len(arms)==17 and sum('fit' in x for x in arms.values())==13
    assert all(x['end']==len(x['recovered'])==8 and x['n']==x['grammar']==0 and not x['lost'] for x in arms.values())
    assert all(x['bytes']==492 for k,x in arms.items() if k!='base')
    small=tokens['small']
    assert all(y[1]!='fn' for s in small.values() for y in s.values())
    assert all(y[1]=='fn' for k,s in tokens['large'].items() if k!='base' for y in s.values())
    assert all(small[k]==small['combined'] for k in ('minus-waves','minus-phase','minus-both','block'))
    lines=[]
    for k,title in (('combined','Sibling turn and waves'),('translation','Shift'),('wide','Wider shift'),
            ('real','Independent shears'),('halves','Split halves'),('block','Block adapter'),
            ('sparse','Sparse adapter'),('seed','Seeded adapter')):
        item=arms[k]
        rec=small[k]
        first=sum(y[1]=='def' for y in rec.values())
        same=sum(y[2]==small['base'][i][2] for i,y in rec.items())
        assert all(y[1] in ('def','(') for y in rec.values())
        lines.append(f"{title} & {item['fit']} & {item['loss']:.4f} & {first} & {same}"+r' \\')
    return dict(gsMicroRows='\n'.join(lines),gsMicroChanged=f"{arms['combined']['words']:,}")
