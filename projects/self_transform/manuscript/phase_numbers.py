"""Recovery, representation and prediction are three distinct observations."""
from live_numbers import get


def count(x):
    return f'{x:,}'


def phase_values():
    f=get('phase_fleet/verdict.json')
    q=get('phase_fit/verdict.json')
    assert f['pass_paths'] and not f['pass_fidelity'] and not f['pass_message']
    assert q['transfer_all'] and len(q['states'])==len(f['rows'])==15
    assert [r['mask'] for r in f['rows']]==list(range(1,16))
    savings=[r['saved_product'] for r in f['rows']]
    assert all(r['joint']['received']==71500900 and r['joint']['cast']==644087808
               and r['saved_product']>0 and r['saved_parity']>0 for r in f['rows'])
    assert sum(r['fewer'] for r in f['rows'])==14 and sum(r['fidelity'] for r in f['rows'])==13
    assert all(r['transfer']<r['product'] for r in q['states'])
    a=q['states'][0]
    assert a['mask']==1 and a['status']=='excluded'
    assert a['product']-a['fit']==a['saving'] and a['product']-a['floor']==a['max_gain']
    names={'joint':'Coupled turns','product':'Independent product','parity':'Parity'}
    rows=[]
    for k,n in names.items():
        clock=f['systems'][k]['timings']['total_s']['median']
        moves=[z[k]['moves'] for z in f['rows']]
        rows.append(f'{n} & {min(moves):,} & {max(moves):,} & {clock:.2f} '+r'\\')
    fit=get('phase_head/verdict.json')
    replay=get('phase_head/agreement.json')
    assert fit['qualifies'] and replay['allow_second_source']
    assert replay['chosen']=='triple' and replay['switches']==100 and replay['predictions']==7168
    assert replay['batches']==46 and replay['matched_events']==93
    roster=fit['methods']
    out=[]
    for key,n in (('four15','Four-bit LoRA, rank 15'),('warm64','FP32 LoRA, rank 64'),
                  ('fixed','Fixed magnitudes'),('phase','Pair rotations'),('triple','Triple'),
                  ('axes','Independent external axes'),('E8','External $E_8$')):
        arm=roster[key]
        out.append(f"{n} & {arm['bytes']:,} & {arm['correct']} & {arm['new']} & {arm['lost']} "+r'\\')
    assert roster['triple']['correct']==replay['correct']==990
    raw=get('phase_head/runs/frozen.json')
    for k,num in [('triple',247),('phase',246)]:
        info=raw['choices'][k]
        assert info['history'][info['chosen']]['selected']==num
    aux=get('phase_channel/decision.json')['rows']['16']
    projected=[]
    for k,name in [('binary','One binary choice'),('multilevel','Multiple levels'),
                   ('phase','Quarter turns'),('coupled','Extra coupling')]:
        c,d=aux[k]['projected']
        projected.append(f'{name} & {c:,} & {d:,} '+r'\\')
    cross=get('phase_protect/rates.json')
    assert cross['authorize']
    rates=[]
    for x in cross['measurements']:
        v=[x['all'][k]['bits'] for k in ['graph','two','three']]+[x['strong_ordinary']]
        rates.append(f"{x['num']}/{x['den']} & "+' & '.join(f"{h/x['total']:.5f}" for h in v)+r' \\')
    return dict(**more_values(),fleetMove='\n'.join(rows),fleetMin=count(min(savings)),fleetMax=count(max(savings)),
                fleetLimit=f"{a['max_gain']/16:,.4f}",fleetGap=f"{(a['fit']-a['floor'])/16:,.4f}",
                fleetFit=f"{a['saving']/16:,.4f}",headComparison='\n'.join(out),
                phasePossible='\n'.join(projected),protectRows='\n'.join(rates))


def more_values():
    v=get('phase_transfer/verdict.json')
    r=v['response']
    assert v['chosen']=='triple' and not v['all_required']
    assert r['decisions']==dict(adapters=True,direct=True,ordinary=False,retention=True,side=False)
    scores=r['scores']
    lo=scores['qat13']['people']
    assert (lo['won'],lo['tied'],lo['lost'])==(92,106,17)
    assert r['cluster']['draws']==20000 and v['clock']['faster']==13
    assert all(v['retention_losses'][k]==0 for k in v['retention_losses'])
    rows=[]
    for key,name in [('byte6','Eight-bit LoRA, rank 6'),('four13','Four-bit LoRA, rank 13'),
                     ('qat13','Rank 13, rounding in training'),('warm56','FP32 LoRA, rank 56'),
                     ('triple','Triple'),('four','Four occupied positions'),('levels','Multiple levels'),
                     ('bare4','External placement code')]:
        a=scores[key]
        rows.append(f"{name} & {a['bytes']:,} & {a['correct']} & {a['wins']} & {a['losses']} "+r'\\')
    assert scores['triple']['correct']==707 and scores['bare4']['correct']==712
    x=get('phase_pivot/verdict.json')
    y=get('phase_pencil/verdict.json')
    assert not x['pass_useful'] and x['round_trips']==540 and len(x['by_owner'])==7
    assert y['pass_function'] and not y['pass_reach'] and y['potential_pairs']==0
    assert y['fits']==y['pencils_with_nonreal']==108 and y['function_pairs']==36
    power,exp=f"{lo['holm']:.2e}".split('e')
    times=v['clock']['times']
    def use(k):return f"{times[k]['median_ns']/1e3:.3f}"
    def total(k):return f"{times[k]['median_total_ns']/1e6:.2f}"
    return dict(homeRows='\n'.join(rows),homePower=power+r'\times10^{'+str(int(exp))+'}',
                homeTail=f"{r['cluster']['lower']*100:.2f}",homeNative=use('native'),
                homeInside=use('inside'),homeTotal=total('native'),homeOther=total('inside'),
                homeOutside=total('outside'),pivotUndo=str(x['round_trips']),pencilCount=str(y['fits']))
