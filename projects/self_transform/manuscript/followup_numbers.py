"""The numerical, deployment and generation comparisons have distinct denominators."""
import math
from contrast_numbers import get


def completed_precision():
    q = get('precision/precision-verdict.json')
    time = get('residue_cpu/verdict.json')
    assert q['active']==84934656 and q['round_trips']==8 and q['virtual']==3*q['active']
    assert q['passes'] and time['root']==get('generation/functions-run/closing.json')['root']
    rows = []
    for tag,title in (('A','Turn and waves'),('Q','Two-bit adapter')):
        data = q['arms'][tag]
        assert data['passed'] and all(data['tests'].values())
        s = data['metrics']
        a,b = s['s23'],s['reverse']
        assert all(v['free']['all_ids_identical'] and v['free']['correct']==8 and v['free']['same']==281
                   and not v['new_lost'] for v in (a,b))
        for v in a,b:
            p = v['projection']
            assert p['product']['n']==7047936 and v['requests']['n']==8*200058
            for u in (p['product'],v['requests']):assert math.isclose(u['rms']**2*u['n'],u['ss'])
        p = b['projection']
        assert p['old_count']==(13852 if tag=='A' else 10444) and p['altered_old']==0
        assert p['altered_excluded']==(13851 if tag=='A' else 10444)
        product = [v['projection']['product']['rms'] for v in (a,b)]
        word = [v['requests']['rms'] for v in (a,b)]
        assert product[0]>product[1] and word[0]>word[1]
        rows.append(title+' & '+' & '.join(f'{n*1e6:.3g}' for n in product)+
                    f' & {word[0]:.4f} & {word[1]:.7f}'+r' \\')
    primary,secondary = time['traces']
    assert time['states']==17 and time['pass_primary'] and [v['full'] for v in time['traces']]==[False,True]
    assert [v['all']['below'] for v in time['traces']]==[100,99] and primary['peeled']['count']==14
    assert all(v['all']['count']==100 for v in time['traces'])
    assert all(time['individual']['Q'][k]['median']<time['individual']['A'][k]['median'] for k in ('start','dest'))
    return dict(projectionRepairs='\n'.join(rows),registeredCost=f"{time['registration_s']:.2f}",
                verifiedOne=f"{primary['all']['median']:.3f}",verifiedMax=f"{primary['all']['maximum']:.3f}",
                verifiedPeel=f"{primary['peeled']['median']:.3f}",verifiedBoth=f"{secondary['all']['maximum']:.3f}")


def decision_check():
    old = get('workflows/policies-verdict.json')
    new = get('decisions/decision-verdict.json')
    trie = get('decisions/trie.json')['B']
    assert old['root']==new['root'] and old['whole']==new['whole']
    c = old['scores']
    assert [len(c[k]['correct']) for k in ('A-base','A-lora','B-base','B-lora','B-examples',
             'AB-lora-AB','AB-examples')]==[1,8,0,3,8,1,14]
    assert trie['split']==24 and trie['tokens']==808 and trie['hits']==796
    assert math.isclose(trie['total_nll'],16*math.log(4)) and trie['classes']==trie['best']==4
    assert sum(sum(v['counts']) for v in trie['nodes'])==trie['split']
    p = new['interpreted']
    assert not new['admitted'] and p['B-revised']['partial']==[0,3,0]
    assert all(v['full']==0 for v in p.values()) and all(not v['lost'] for v in new['retention'].values())
    lines = []
    for key,title in (('previous','Ordinary loss'),('revised','Extra decisions')):
        a = new['figures'][key]
        assert a['split']+a['remainder']==a['hit']
        lines.append(f"{title} & {a['split']} & {a['remainder']} & {a['ordered']} & "
                     f"{a['split_nll']:.3f} & {a['all_nll']:.3f}"+r" \\")
    return dict(decisionCheckRows='\n'.join(lines),blindTrieNLL=f"{trie['nll']:.4f}")


def outside_check():
    r = get('dispatch/reported.json')
    assert r['words']['bytes']==9054 and r['words']['jobs']==107 and r['lexical']['jobs']==108
    assert all(x['rejected'] for x in r.values())
    i = get('slot_calls/slot-layout.json')
    v = get('slot_calls/veto.json')
    assert v['inputs']==i['inputs'] and i['dev_unseen_values']==101 and len(i['dev_unseen_types'])==3
    assert sum(bool(set(r['slots'])&set(i['dev_unseen_types'])) for r in i['cases']['dev'])==3
    assert i['fresh']['count']==192 and len(i['cases']['fit'])==256 and len(i['cases']['dev'])==128
    assert v['eligible'] and len(v['arms'])==12 and max(x['exact'] for x in v['arms'].values())==38
    assert v['arms']['features-features-one']['action']==101 and v['arms']['features-features-one']['arguments']==49
    rows = []
    for x in ('words','features'):
        for y in ('words','features'):
            arms = [v['arms'][x+'-'+y+'-'+key] for key in ('free','one','typed')]
            rows.append(f"{x.title()} & {y.title()} & {arms[1]['action']} & {arms[1]['arguments']} & "+
                        ' & '.join(str(z['exact']) for z in arms)+r' \\')
    return dict(outsideSlots='\n'.join(rows))


def recovery_check():
    f=get('float_merge/summary.json')
    d=get('narrow_merge/summary.json')
    v=get('recovery_cost/cost.json')
    x=get('narrow_merge/direct.json')
    assert f['restored']==2304*3072*3*15 and f['raw']==4714604 and f['snap']==22
    assert f['largest_recovery_B']==27 and min(r['recovery_B'] for r in f['rows'])==0
    lines=[r'FP32 & 22 & --- & 0--27 \\']
    ratios=[]
    for mode in ('bf16','fp16'):
        ns=d[mode]
        states=ns['states']
        assert len(states)==15 and set(states)==set(v[mode])
        assert ns['source_fail']==sum(st['source_fail'] for st in states.values())
        assert all(s['conversion']==(5248 if mode=='fp16' else 0) for s in states.values())
        framed=[]
        optimal=[]
        counts=get('recovery_cost/sizes.json')
        for state,rec in v[mode].items():
            product=1
            for key in ('11','17','23'):
                obs=counts['sites'][key][state][mode]
                assert obs['output']==x['sites'][key][state][mode]['ordinary']
                product*=math.prod(int(m)**n for m,n in obs['multiplicities'].items())
            minimum=(product-1).bit_length()
            assert rec['optimal_bits']==minimum and rec['optimal_B']==(minimum+7)//8
            assert rec['packed_framed_B']==states[state]['side_B']
            assert rec['packed_bits']==states[state]['idx_bits']>=minimum
            ratios.append(rec['packed_bits']/minimum-1)
            framed.append(rec['packed_framed_B'])
            optimal.append(rec['optimal_B'])
        lines.append(f"{mode.upper()} & {ns['source_fail']:,} & {min(optimal):,}--{max(optimal):,} & "
                     f"{min(framed):,}--{max(framed):,}"+r' \\')
    assert d['bf16']['accepted']==0 and d['fp16']['accepted']==15 and max(ratios)<.0119
    t=d['motion']
    assert t['sites_verified']==300 and t['peel']==6 and t['full_returns']==10 and t['root']
    assert t['work']==67216 and t['ms']['wall_ns']['under20']==0
    return dict(inverseCostRows='\n'.join(lines),inverseNaive=f"{f['raw']:,}",inverseUses=f"{f['restored']:,}",
                inversePremium=f"{math.ceil(max(ratios)*10000)/100:.2f}",inverseConversion='5,248',
                inverseSpare=f"{d['fp16']['minimum_spare']:,}",
                inverseFlips=f"{max(s['flips'] for s in d['fp16']['states'].values()):,}",
                inverseHashes=t['sites_verified'],inverseScalar=f"{t['ms']['wall_ns']['median']:.3f}")


def history_check():
    d=get('stack_drift/measured.json')
    v=get('stack_drift/audit.json')
    path=get('narrow_merge/schedule.json')
    assert d['order']==path and len(path)==100 and path.count('')==10 and not d['synthetic']
    pulls=[k for k in range(1,100) if path[k]=='CV' and path[k-1]=='HCV']
    assert len(pulls)==6 and d['spot']==v['position_checks']==9*3072*12*100
    assert v['validations']==192 and len(v['controls'])==12
    for key,a in v['controls'].items():
        seq=[x['trajectories'][key]['records'] for x in d['sites'].values()]
        steps=[sum(z[0] for z in r) for r in zip(*seq,strict=True)]
        assert a['final']==steps[-1] and a['hits']==steps.count(0)
        assert a['exports'][-1]==sum(q[-1][1] for q in seq)
        assert a['returns']==[n for n,s in zip(steps,path,strict=True) if s=='']
        assert a['peel']==[steps[j] for j in pulls]
        if key!='fp32-repair':assert a['hits']<100 and a['clean']==a['peel'].count(0)==0
    c=v['controls']
    assert c['fp32-snap']['returns']==[5]*10 and c['fp32-repair']['hits']==100
    ops=['difference','replace','snap']
    lines=[]
    for tag in ('bf16','fp16','fp32'):
        lines.append(tag.upper()+' & '+' & '.join(f"{c[tag+'-'+k]['final']:,}" for k in ops)+r' \\')
    def triple(values):return '{}, {} and {}'.format(*values)
    final=[c['fp32-'+k]['exports'][-1] for k in ops]
    all_idle=[c['fp32-'+k+'-idle']['final'] for k in ops[:2]]+[c['fp32-snap']['final']]
    return dict(historyRows='\n'.join(lines),historyExport=triple(final),historyEvery=triple(all_idle),
        historyImages=c['fp32-repair']['hits'],historyTargets=v['validations'],historyWords=f"{d['spot']:,}")


def grid_numbers():
    early=get('integer_bridge/refused.json')
    sites=get('integer_bridge/grouped.json')['sites']
    audit=get('integer_bridge/audited.json')
    clock=get('integer_bridge/checked-mac.json')
    r=clock['modes']
    assert clock['path']==get('narrow_merge/schedule.json')
    assert audit['bf16']==['inside','side'] and audit['all_under_five_percent']
    assert len(audit['relative'])==15 and all(z['moves']==100 for z in r.values())
    bad=bits=0
    slack=[]
    for k,layer in early.items():
        rows=layer['rows']
        assert layer['source']==sites[k]['source'] and len(rows)==2304
        assert layer['bad']==[i for i,(_,n,m) in enumerate(rows) if n>m]
        bad+=len(layer['bad'])
        bits+=sum(n for _,n,m in rows)
        slack.extend(sum(m-n for _,n,m in rows[i:i+32]) for i in range(0,2304,32))
    assert len(slack)==216 and min(slack)==audit['min_margin']>0
    assert bits==audit['index_bits'] and bad==12
    assert r['inside']['external']==r['inside']['offset']==0
    assert r['inside']['checked']==102 and r['inside']['final_bf16'] and not r['plain']['final_bf16']
    assert r['side']['final_bf16'] and r['inside']['exponents']==6912
    assert r['inside']['payload']==2*3*2304*3072
    assert r['inside']['roots']['-1']==r['plain']['roots']['-1']
    values=audit['relative']
    assert all(q['grid']<q['carried']<q['half'] for q in values.values())
    for key,z in values.items():
        for kind,val in z.items():
            error=math.fsum(s['norms'][key][kind] for s in sites.values())
            d=math.fsum(s['norms'][key]['signal'] for s in sites.values())
            assert math.isclose(math.sqrt(error/d),val,rel_tol=1e-12)
    def bounds(key):
        p=[q[key]*100 for q in values.values()]
        return f'{min(p):.3f}--{max(p):.3f}'
    return dict(gridLoss=f"{audit['lost']:,}",gridBudget=f"{bits:,}",gridCarriers=f"{audit['changed']:,}",
                gridSpare=f"{min(slack):,}",gridBad=bad,gridOrdinary=bounds('grid'),gridInside=bounds('carried'),
                gridHalf=bounds('half'),gridStream=f"{r['side']['external']+r['side']['offset']:,}",
                gridReturn=f"{r['inside']['last_commit_ns']/1e6:.2f}")


def paired_grid():
    a=get('integer_complex/numerical.json')
    p=get('integer_complex/checked-mac.json')
    b=get('inactive_heads/numerical.json')
    q=get('inactive_heads/expected.json')
    run=get('inactive_heads/arm.json')
    baseline=get('integer_complex/destinations.json')
    assert baseline['packets']==q['packets']==p['packets']
    assert all(x['bf16_exit'] and x['verified']==100 and x['peels']==10 for x in a['check']['runs'])
    assert p['host']=='arm64' and p['team']==1 and p['lanes']==1 and not p['timed']
    elapsed=sorted(v[1] for v in p['runs'][0]['moves'][1:-1])
    assert p['runs'][0]['mode']=='inside' and min(elapsed)>20000000
    proof=b['proof']
    modes=b['arm']['modes']
    assert all(k['product_count']==96 and k['peels']==10 and k['visits']==100 for k in modes.values())
    count=sum(k[0] for k in q['blocks'])
    assert proof['fields']==count and len(q['blocks'])==216 and proof['largest']==max(k[0] for k in q['blocks'])
    assert proof['ones']==sum(k[1] for k in q['blocks']) and proof['passive']==216*32768
    assert proof['conventional']==sum((k[0]+7)//8 for k in q['blocks'])+868
    assert q['min_bits']==proof['lower_bits'] and q['min_bits']<=count
    assert b['arm']['equal_products']==96 and a['check']['runs'][1]['bytes']['external']+868==197624
    m=run['modes']
    for k,v in m['masked']['products'].items():
        assert [(n,h) for n,h,_ in v]==[(n,h) for n,h,_ in m['index']['products'][k]]
    worst=max(v['worst'] for v in modes.values())
    assert worst<1.e-5
    for key,(low,high) in proof['ratios'].items():
        signal=sum(t['states'][key]['energy'] for t in q['sites'].values())
        err=sum(t['states'][key]['error'] for t in q['sites'].values())
        assert math.isclose(math.sqrt(err/signal),low)
        assert math.isclose(a['numerical']['side']['states'][key]['relative'],high)
        assert low<=high and high<a['numerical']['inside']['states'][key]['relative']
    def bounds(x):
        return f'{100*min(x):.3f}--{100*max(x):.3f}'
    return dict(phaseOrder=f"{a['numerical']['inside']['swap']['AB']:,}",
                phaseInside=bounds([z['relative'] for z in a['numerical']['inside']['states'].values()]),
                phaseIndex=bounds([k[1] for k in proof['ratios'].values()]),
                phaseBoth=bounds([k[0] for k in proof['ratios'].values()]),
                phaseIndexBytes=f"{proof['conventional']:,}", phaseBits=f'{count:,}',
                phaseLower=f"{(q['min_bits']+7)//8:,}", phaseMost=f"{proof['largest']:,}",
                phaseHidden=f"{proof['ones']:,}", phaseDot=f'{worst*1.e7:.3g}',
                phaseMedian=f'{(elapsed[49]+elapsed[50])/2e6:.2f}')
