"""Verify the language and intervention results together before typesetting."""
from contrast_numbers import get
import statistics


def edited_programs():
    public=get('languages/language-qualification.json')
    h=public['hemlang']
    assert h['admit'] and h['n']==len(h['added'])==16 and not public['conditions']['hemlang']['lost']
    assert h['summary']['base']['exact']==0
    assert not public['aag1091']['admit'] and len(public['conditions']['aag1091']['lost'])==2
    translated=get('languages/languages-run/base-translated.json')
    assert sum(row['pass_semantic'] for row in translated.values())==15
    a=get('generation/audit.json')
    p=a['counts']
    assert not a['advantage']
    labels={'base':'Base','syntax':'Syntax instruction','shots':'Four examples',
            'teacher':'Full published adapter','rank4':'Fitted rank four',
            'q2':'Two-bit rank one','fwht':'Seeded rank one',
            'shift':'Fitted translation','real':'Three free shears',
            'sibling':'Turn and two waves','cross':'Across groups',
            'no-spin':'Remove turn','no-wave':'Remove waves','no-both':'Remove both'}
    assert len(labels)==len(p)==14
    order=[len(p[k]['correct']) for k in labels]
    assert order==[0,1,8,8,8,8,0,7,8,8,7,7,7,4]
    assert len(p['base']['recovered'])==8 and p['q2']['facts']==p['sibling']['facts']==15
    row=[]
    for k,v in labels.items():
        q=p[k]
        loss=f"{q['fit']['loss']:.5f}" if q.get('fit') else '--'
        row.append(f"{v} & {loss} & {q['grammar']} & {len(q['correct'])} & {len(q['recovered'])} & {q['facts']} & {q['seconds']:.2f} "+r"\\")
    reads={k:get('generation/functions-run/'+k+'.json') for k in labels}
    same=['shots','q2','sibling','rank4','real']
    assert len({reads[k]['work']['output_ids'] for k in same})==1 and p['sibling']['emitted']==281
    assert all(p[k]['packed']==4092 for k in ['q2','shift','real','sibling','cross','fwht'])
    assert p['sibling']['fit']['hits']==280
    weights=next(r['weights'] for r in get('generation/geometry.json') if r['label']=='sibling.gs12')
    assert list(weights)==['11','17','23'] and all(q['parity']==q['rank_hi']==2048 for q in weights.values())
    assert sum(q['moves'] for q in weights.values())==14140959
    noise=[q['spectrum']['tail'][2] for q in weights.values()]
    receipt=reads['sibling']['action']
    assert receipt['undo']['states']==get('generation/functions-run/closing.json')['root']
    base='gqa_cpu/'
    time=get(base+'verdict-gqa.json')
    source=get(base+'amd-gqa.json')
    assert time['sets']==15 and source['bytes']==84934656
    assert all(r['sha']==time['root'] for r in source['traces'])
    clocks=[]
    for label,q in zip(('Destination','Both'),time['checks'],strict=True):
        v=q['wall']
        assert v['count']==100 and q['proof']==100
        clocks.append(f"{label} & {v['median']:.2f} & {q['removed']['median']:.2f} & {v['p99']:.2f} & {v['maximum']:.2f} & {v['below']} "+r"\\")
    assert [q['wall']['below'] for q in time['checks']]==[100,99]
    return dict(gsHemRows='\n'.join(row),gsSwitch='\n'.join(clocks),gsCount=f"{sum(q['moves'] for q in weights.values()):,}",
                gsTokens=p['sibling']['emitted'],gsEnergyLow=f"{100*min(noise):.1f}",gsEnergyHigh=f"{100*max(noise):.1f}",
                gsInit=f"{source['register_ns']/1e9:.2f}",gsInstall=f"{receipt['start_s']*1000:.2f}",
                gsUndo=f"{receipt['return_s']*1000:.2f}",gsFit=f"{a['initial']['seconds']+p['sibling']['fit']['total_s']:.1f}",
                gsPeak=f"{a['peak']/1048576:.2f}")


def sharing_limits():
    first=get('span/summary.json')
    vals=get('cells/summary.json')['fits']
    rows=[]
    for name,title in [('teacher','Published adapter'),('rank4','Fitted rank four')]:
        p=vals[name]
        m=p['layouts']['sibling']['mean']
        assert not p['complex_pass']
        band=[v for v in first if v['layout']=='sibling' and v['name']==name]
        assert len(band)==3
        a=[p['agg']['upper'],m['shift'],m['both'],m['wide'],p['agg']['refit']]
        rows.append(title+' & '+' & '.join(f'{100*v:.4f}' for v in a)+r' \\')
    return dict(gsLayout='\n'.join(rows))


def hybrid_run():
    q=get('hybrid/hybrid-outcome.json')
    shape=get('hybrid/shape.json')
    assert shape['overflow'] and shape['products']==108 and max(shape['max_relative'].values())<1.e-4
    assert q['repeated'] and q['states']==8 and q['switches']==17
    assert q['sites']==get('generation/functions-run/closing.json')['root']
    v=q['outcomes']
    assert q['all_parity'] and [v[k]['device'] for k in ('base','rank4','q2','sibling','cross')]==[0,8,8,8,7]
    assert sum(r['calls'] for r in v.values())+210==q['calls']
    assert all(r['device']==r['cpu'] and not r['changed'] for r in v.values())
    clock=[1e3*get(f'hybrid/hybrid-run/step-{i:02d}.json')['move']['seconds'] for i in range(1,14)]
    for label in ('sibling','cross'):
        r=get('hybrid/hybrid-run/'+label+'.json')
        clock.extend([1e3*r[k]['seconds'] for k in ('move','undo')])
    assert len(clock)==17 and q['workspace']==19353600
    return dict(gsMedian=f"{statistics.median(clock):.2f}",gsLongest=f"{max(clock):.2f}",
                gsProducts=f"{q['calls']:,}",gsOutTokens=f"{sum(r['tokens'] for r in v.values()):,}",
                gsError=f"{max(r['absolute'] for r in v.values()):.6f}",
                gsTraffic=f"{(q['transfer_in']+q['transfer_out'])/(2**30):.2f}",
                gsSession=f"{q['session_s']:.0f}")
