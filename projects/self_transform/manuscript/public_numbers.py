"""Recount public-adapter, projection and generation results directly from measurement records."""
import json,math,statistics
from pathlib import Path

def public_values():
    root=Path('../inkling_warp_v11')
    def get(folder,name):
        return json.loads((root/folder/name).read_text())
    public='peft_live'
    data=get(public,'receipts/verdict.json')
    raw=get(public,'receipts/start.json')
    restored=get(public,'receipts/end.json')
    assert raw['initial']==restored['state']
    assert raw['base']['sha']==restored['restored']['sha']
    items=[x for x in data['items'] if x['status']=='tested']
    assert len(items)==9 and len(data['items'])==11
    assert data['sites']==sum(x['matrices'] for x in items)==940
    assert sum(x['checked'] for x in get(public,'crosscheck.json')['adapters'])==data['sites']
    correct=sum(y>n if r['gold']=='YES' else y<=n for y,n,r in zip(raw['base']['yes'],raw['base']['no'],get('signed','retain.json'),strict=True))
    assert correct==data['common']['base']['correct']
    for x in items:
        assert x['published']['correct']==correct
        assert x['published']['q16']['top_same']==x['published']['q16']['binary_same']==16
        r=get(public,"receipts/item-%02d.json"%x['index'])
        assert r['published']['top']==raw['base']['top']
        for op in ('direct','compact'):
            assert r[op]['undo']['state']==raw['initial']
            assert r[op]['evaluation']['top']==r['published']['top']
            assert x[op]['evaluation']['published']['binary_same']==16
    out=dict(pubCount=len(items),pubSites=data['sites'],pubInverse=2*len(items),
             pubChecks=16*len(items),pubUnion=len(raw['projection']),pubCorrect=correct,
             pubMax=f"{max(x['direct']['evaluation']['published']['max_abs'] for x in items):.2f}",
             pubInstall=f"{statistics.median(x['compact']['apply']['total_s'] for x in items):.3f}",
             pubUndo=f"{statistics.median(x['compact']['undo']['total_s'] for x in items):.3f}",
             pubSmall=f"{min(x['packet_bytes'] for x in items)/1e6:.2f}",
             pubBig=f"{max(x['packet_bytes'] for x in items)/1e6:.2f}",
             pubCodes=f"{raw['code_bytes']/1e9:.3f}",pubScales=f"{raw['scale_bytes']/1e6:.3f}")
    domain='complex_turn'
    obs=get(domain,'observed/verdict.json')
    cases=get(domain,'turns.json')['items']
    def gold(r):
        active=set(r[3])
        if not r[2] or len(active)>1:return 'Ask first'
        if active:return 'Bay '+active.pop()
        return 'Try again' if r[4]==1 else 'Ask first'
    def turns(k):
        record=get(domain,f'observed/{k}.json')
        return [z['text'] for z in record['items']],[z['logit_sha'] for z in record['rounds']]
    classes=('base','teacher','without','linear','alternative','ablated','complex')
    names=('Base','Full adapter','Omit the two sites','Fitted translation',
           'Four-bit SVD','Set fitted angle to zero','Fitted rotation')
    lines=[]
    for k,title in zip(classes,names,strict=True):
        s=obs['endpoint'][k]
        responses,_=turns(k)
        assert sum(z==gold(r)+'<|end_message|>' for r,z in zip(cases,responses,strict=True))==s['exact']
        assert sum(z.startswith(gold(r)) for r,z in zip(cases,responses,strict=True))==s['content']
        assert sum(z==w for z,w in zip(responses,turns('teacher')[0],strict=True))==s['matches']
        lines.append(f"{title} & {s['content']} & {s['exact']} & {s['tp']} & {s['matches']} "+r'\\')
    assert turns('base')==turns('restored') and turns('external')==turns('complex')
    assert not obs['eligible'] and not obs['behavioral_signal']
    assert obs['endpoint']['teacher']['false_answer']==['parcel-13']
    assert turns('teacher')[0][12]=='Try again after'
    assert all(turns('teacher')[0][i-1]==gold(cases[i-1])+'\n' for i in [3,12])
    out.update(pubRows='\n'.join(lines))
    comparisons='complex_budget'
    result=get(comparisons,'verdict.json')
    assert result['training']['winner']=='phase_turn'
    variants=('four8','uniform','scalar','vector_turn','phase_turn','phase_turn_live')
    labels=('Rank eight, four bits','Choose bits per component','Also fit scalar levels',
            'Vector codes and head angles','Also allow phase codes','Lift the live weights')
    cols=[]
    lifts=0
    restored_count=0
    for site in (17,23,11):
        xs=[get(comparisons,f'measured/{site}/{j:02}.json') for j in range(1,10)]
        means=[statistics.mean(math.sqrt(row['arms'][a]['apply']['sse']/row['ss']) for row in xs) for a in variants]
        cols.append(means)
        for row in xs:
            assert all(z['undo']['sha']==row['initial'] and z['packet_bytes']==21760 for z in row['arms'].values())
            lifts+=row['arms']['phase_turn_live']['relative']>row['arms']['phase_turn']['relative']
            restored_count+=len(row['arms'])
    assert lifts==27 and restored_count==result['total_restorations']==270
    ratios=result['results']['11']['source_ratios']
    assert len(ratios)==7 and all(r[0]<1 for r in ratios.values())
    trial=get('complex_lora','verdict.json')
    assert trial['selection']['winner']=='cayley'
    assert not trial['transfer']
    out.update(pubMatrixRows='\n'.join(label+' & '+' & '.join(f'{x:.2%}'.replace('%',r'\%') for x in vals)+r' \\' for label,*vals in zip(labels,*cols,strict=True)),
               pubPass=sum(r[0]<=.99 for r in ratios.values()),pubWorse=lifts,pubReversals=restored_count,
               pubFirst=f"{100*trial['results']['23']['mean']['cayley']:.2f}")
    return out
