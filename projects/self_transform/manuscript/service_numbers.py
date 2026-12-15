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
