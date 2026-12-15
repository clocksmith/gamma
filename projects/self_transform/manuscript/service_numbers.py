"""Public service receipts only. Numbers below are observations on development inputs."""
from contrast_numbers import get


def replay():
    a=get('phase_service/audit.json')
    before=get('phase_service/phase-session/opening.json')
    end=get('phase_service/phase-session/closing.json')
    stages=get('phase_service/phase-session/probes.json')
    ids=end['output']
    v=a['verification']
    assert v['checkpoint']==before['scope']['full']==end['stamp']['full']
    assert v['oldest_equals_direct'] and v['exact'] and a['behavior'] and a['identical']
    assert a['speed'] and before['scope']['other_count']==819
    clocks=v['changes']
    assert clocks['under20']==clocks['n']==100 and clocks['peels']==10 and clocks['max_ms']<20
    assert len({ids[k] for k in ('library','fused','sibling','real','cross','side','shots')})==1
    assert ids['base']==ids['idle'] and ids['no-wave']==ids['no-spin']
    answers=a['answers']
    assert all(x['facts']['binary']==x['facts']['full']==15 and
               not x['facts']['lost'] and not x['facts']['lost_full'] for x in answers.values())
    assert answers['base']['native']==0 and answers['base']['semantic']==8
    assert [answers[n]['native'] for n in ('sibling','shift','no-spin','no-wave')]==[8,6,7,7]
    assert answers['sibling']['cost']['emitted']==281
    table=[]
    for k,name in [('base','Base'),('library','LoRA, library'),('fused','LoRA, fused'),
                   ('sibling','Turn and waves'),('real','Real shears'),('shift','Refitted shift'),
                   ('no-spin','Turn removed'),('no-wave','Waves removed'),('shots','Four examples')]:
        r=answers[k]
        c=r['cost']
        table.append(' & '.join([name,str(r['native']),str(c['input_tokens']),str(c['emitted']),
                    f"{c['cache_bytes']/1e6:.1f}",f"{c['generation_s']:.2f}"])+r' \\')
    register=stages['registry']['embedded']['registration']
    m=register['storage']
    assert register['threads']==6 and register['lanes']==16
    assert m['live']==42467328 and m['packets']==3*4092 and m['external']==m['offsets']==0
    assert (m['coefficients'],m['exponents'],m['sine_table'])==(3456,6912,4096)
    assert (m['registration_worker'],m['serving_worker'])==(200708,4276)
    assert stages['lora_bytes']==64512
    assert all(get('integer_complex/measured.json')['clock']['speed'].values())
    heads=get('inactive_heads/measured.json')
    assert all(heads['strict'].values()) and heads['cpu']['equal_products']==96
    d=dict(replayRows='\n'.join(table),replaySetup=f"{register['registration_ns']/1e6:.2f}",
           replayExit=f"{v['exit_ms']['embedded']:.2f}",
           replayMeta=f"{sum(m[s] for s in ('ledger','merkle','references')):,}")
    for name,key in (('Enter','entry_ms'),('Median','median_ms'),('P99','p99_ms'),
                     ('Max','max_ms'),('Peel','peel_median_ms')):
        d['replay'+name]=f"{clocks[key]:.2f}"
    return d


def head_costs():
    from statistics import median
    reading=lambda f:get('head_service/'+f+'.json')
    a=reading('recount')
    reference=a['baseline_check']
    assert reference['post_run_correction'] and reference['original_auditor']=='rejected at base'
    assert reference['initial']==reference['restored']==reference['admitted_reader']
    assert reference['initial']==get('phase_service/phase-session/closing.json')['final']['raw_sha']
    assert reference['initial']!=reference['rank_digest'] and reference['prior_top_changes']==0
    fractions=reading('scope')
    assert a['same_MI'] and a['all_tokens_same'] and fractions['comparable']
    rows={tag:[reading(f'head-session/{i:02d}-{tag}') for i in range(1,9)] for tag in 'MIFL'}
    assert len(a['correct'])==32 and set(a['correct'].values())=={8}
    assert {d['work']['emitted'] for v in rows.values() for d in v}=={281}
    assert a['root']==reading('head-session/opening')['scope']['full']
    assert a['root']==reading('head-session/closing')['stamp']['full']
    out=[]
    times={}
    maxima=[]
    primary=[]
    costs=('ready','bf16','cold')
    hashes=[]
    for bill in costs:
        v=a['verification_input_bytes']['I'][bill]
        assert a['verification_input_bytes']['M'][bill]==v
        sizes={a['total_hash_input_bytes'][f'{j:02d}-{arm}'][bill] for j in range(1,9) for arm in 'MI'}
        assert len(sizes)==1 and min(sizes)>v
        hashes.append(v)
    for tag,name in [('M','Embedded'),('I','Index'),('F','LoRA, fused'),('L','LoRA, library')]:
        arm=a['arms'][tag]
        assert arm['passed'] and arm['facts']['binary']==arm['facts']['full']==15
        assert not arm['facts']['lost'] and not arm['facts']['lost_full']
        if tag in 'MI':
            s=arm['storage']
            assert s['live']==42467328 and s['packets']==12276
            assert s['external']+s['offsets']==(0 if tag=='M' else 131396)
        else:
            assert arm['storage']=={'decoded':64512}
        values=[name]
        for bill in costs:
            samples=times[tag,bill]=[d[bill+'_ns'] for d in rows[tag]]
            assert median(samples)/1e6==arm['timing'][bill]['median_ms']
            values.append(f'{median(samples)/1e9:.2f}')
            shares=[]
            for duration,d in zip(samples,rows[tag],strict=True):
                p=d['projection']
                assert p['calls']==7*p['steps']
                shares.append((duration-d['inference_ns']+round(p['seconds']*1e9))/duration)
            bound=fractions['arms'][tag][bill]
            assert max(shares)==bound['maximum'] and median(shares)==bound['median']
            maxima.append(max(shares))
            if bill!='cold':
                primary.append(max(shares))
        if tag=='M':
            values+=['---','---']
        else:
            test=a['switch_and_inference'][tag]
            passes=[]
            for bill in costs[:2]:
                pairs=list(zip(times['M',bill],times[tag,bill],strict=True))
                wins=sum(100*x<=95*y for x,y in pairs)
                assert test['cost'][bill]['under']==wins
                values.append(str(wins))
                passes.append(wins==8)
            assert test['passed']==all(passes)
        out.append(' & '.join(values)+r' \\')
    assert [a['switch_and_inference'][k]['cost'][b]['under']
            for k in 'IFL' for b in costs[:2]]==[1,1,1,1,0,0]
    assert max(primary)<0.0074 and max(maxima)<0.0115
    return dict(burstPrimary=f'{max(primary)*100:.3f}',burstRows='\n'.join(out),burstMax=f'{max(maxima)*100:.3f}',
                burstHashReady=f'{hashes[0]:,}',burstHashReturn=f'{hashes[1]:,}',
                burstHashCold=f'{hashes[2]:,}')
