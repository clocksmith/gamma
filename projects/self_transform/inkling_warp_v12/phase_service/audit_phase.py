"""Independent receipt reader, no projection runtime, model or generated text."""
from __future__ import annotations
import sys,math,json,statistics
from pathlib import Path
from audit_rank import require,read,pin,stamp,probes,loads

HERE=Path(__file__).resolve().parent
LEGACY=HERE/'../generation/functions-run'
RUN=HERE/'phase-session'
LABELS=('base','library','fused','idle','sibling','cross','real','shift','no-spin','no-wave','side','shots')
WALK=('base','library','fused','idle','sibling','AB','ABC','BC-peeled','C','BC-direct','cross','real',
      'shift','no-spin','no-wave','side','shots')
EXPECTED=('','','','~','A','AB','ABC','BC','C','BC','B','C','A','B','C','A','')
UNMERGED=('base','library','fused','shots')
PREVIOUS={'library':'q2','fused':'q2','side':'sibling','idle':'base'}
STORE=('embedded','controls','side')
ROOT='db5164e8ccda3779561ba5ad76cc63f262c00b8a346c5c282b3c816ffe896a3b'


def match(x,y):
    return all(x[k]==y[k] for k in ('yes','no','top','sha','raw_sha'))


def feature_check(x):
    require(stamp(x['raw_sha']) and x['sha']==pin([x['raw_sha']]),'raw probe digest')
    return probes(x)


def ret(original,new):
    b,f=feature_check(original)
    raw,anyword=feature_check(new)
    return dict(binary=len(raw),full=len(anyword),lost=sorted(b-raw),lost_full=sorted(f-anyword),
                changed=sum(k!=v for k,v in zip(original['top'],new['top'],strict=True)))


def check_move(step,tag,source,target,lookup):
    require(source!=target and step['owner']==tag and step['source']==source and step['target']==target,
            ('edge',tag,source,target))
    require(step['digest']==lookup[tag][target] and type(step['ns']) is int and step['ns']>0,'signature or time')
    return step['ns']/1e6


def landmarks():
    ref=read(HERE/'local-roots.json')
    docs={}
    for k in STORE:
        lut={}
        for i,h in ref[k]['roots']:
            require(lut.setdefault(i,h)==h and len(bytes.fromhex(h))==128,'registration')
        require(set(lut)==set(range(-1,8)) and len(set(lut.values()))==9,'states')
        target=read(HERE/('controls.json' if k=='controls' else '../integer_complex/destinations.json'))
        for i,label in enumerate(('','A','B','AB','C','AC','BC','ABC')):
            arm='side' if k=='side' else 'inside'
            refleaf=''.join(target['sites'][s]['results'][arm][label]['tree'] for s in ('11','17','23'))
            require(lut[i][:192]==refleaf,'direct oracle')
        docs[k]=lut
    return docs


def timings(rows,roots):
    first=check_move(rows['entry'],'embedded',-1,0,roots)
    path=[0]+[1,3,7,6,4,5,2,7,1,0]*10
    costs=[check_move(step,'embedded',a,b,roots)
                 for step,a,b in zip(rows['changes'],path[:-1],path[1:],strict=True)]
    peel=costs[3::10]
    return dict(entry_ms=first,n=len(costs),under20=sum(z<20 for z in costs),max_ms=max(costs),
                median_ms=statistics.median(costs),p99_ms=sorted(costs)[98],peels=len(peel),
                peel_max_ms=max(peel),peel_median_ms=statistics.median(peel))


def events(history,registry,lookup):
    require(tuple(v['name'] for v in history)==WALK and tuple(v['state'] for v in history)==EXPECTED,'order')
    by={v['name']:v for v in history}
    require(match(by['BC-peeled']['facts'],by['BC-direct']['facts']),'BC discrepancy')
    for k in WALK:
        m=by[k]
        require(m['probe']['calls']==7 and m['probe']['steps']==1 and m['on_ns']>0 and m['off_ns']>0,'retention cost')
        feature_check(m['facts'])
        if k in (*UNMERGED,'idle'):require(m['move'] is None,'unexpected move')
    expected={'sibling':(0,1),'AB':(1,3),'ABC':(3,7),'BC-peeled':(7,6),'C':(6,4),
              'BC-direct':(0,6),'cross':(6,2),'real':(2,4)}
    for k,(x,y) in expected.items():check_move(by[k]['move'],'embedded',x,y,lookup)
    check_move(registry['embedded']['idle'],'embedded',4,0,lookup)
    check_move(by['side']['move'],'side',-1,1,lookup)
    for k,x,y in [('shift',-1,1),('no-spin',1,2),('no-wave',2,4)]:
        check_move(by[k]['move'],'controls',x,y,lookup)
    exits={}
    for tag in STORE:
        row=registry[tag]
        exits[tag]=check_move(row['exit'],tag,1 if tag=='side' else 4,-1,lookup)
        r=row['registration']
        require(r['lanes']==16 and r['threads']==6 and 0<r['proof_ns']<r['registration_ns']
                and r['initial']==r['final']==lookup[tag][-1],'proof')
        storage=r['storage']
        require(storage['live']==42467328 and storage['packets']==12276 and storage['exponents']==6912 and
                storage['external']==(196756 if tag=='side' else 0),'charging')
    return by,exits


def compare(row,arm,judged,base,raw):
    w=row['work']
    r=row['projection']
    q=row['facts']
    require(all(row[k]==raw[k] for k in raw),'history consistency')
    require(w['cap']==96 and set(judged)==set(w['keys']) and len(judged)==8 and
            w['emitted']==sum(x['n'] for x in judged.values()),'emissions')
    require(r['nodes']==w['nodes']+w['emitted']-8 and r['steps']==len(w['elapsed'])+1
            and r['calls']==7*r['steps'] and w['emitted']==8+sum(n for n,_ in w['elapsed']),'trace')
    require(0<=r['seconds']<=w['seconds']<=row['generation_ns']/1e9 and
            abs(w['seconds']-w['prefill_s']-w['decode_s'])<1e-6,'timing')
    earlier=PREVIOUS.get(arm,arm)
    old=read(LEGACY/(earlier+'-scored.json'))
    inputs=read(LEGACY/(earlier+'.json'))['work']
    require(w['inputs']==inputs['inputs'] and w['prefix']==inputs['prefix'],'input changed')
    for x in judged.values():
        require(stamp(x['sha']) and 0<x['n']<=96 and (x['n']==96 or x['ended']) and
                0<=x['hits']<=324 and 0<=x['semantic_hits']<=324 and
                x['native']==bool(x['ended'] and x['hits']==324 and x['parsed']) and
                x['converted']==bool(x['ended'] and x['semantic_hits']==324),'grade')
    diff=sorted(k for k,v in judged.items() if v['sha']!=old[k]['sha'])
    good=sorted(k for k,v in judged.items() if v['native'])
    cost=dict(input_tokens=w['prefix'],nodes=w['nodes'],emitted=w['emitted'],cache_bytes=w['cache_bytes'],
              generation_s=row['generation_ns']/1e9,prefill_s=w['prefill_s'],decode_s=w['decode_s'],
              projections_s=r['seconds'],enter_ms=row['on_ns']/1e6,release_ms=row['off_ns']/1e6)
    return dict(native=len(good),semantic=sum(v['converted'] for v in judged.values()),changed_vs_previous=diff,
                earlier=earlier,failed=sorted(set(judged)-set(good)),facts=ret(base,q),cost=cost)


def audit():
    def doc(x):return read(RUN/(x+'.json'))
    begin,last,cycle,log=(doc(k) for k in ('opening','closing','cycle','probes'))
    events_log=[loads(line) for line in (HERE/'phase-events.jsonl').read_text().splitlines()]
    entries=[e for e in events_log if e['event']=='written']
    require([e['name'] for e in entries]==['opening',*LABELS[:3],'cycle',*LABELS[3:],'probes','closing'],'events')
    for q in entries:require(q['digest']==pin(doc(q['name'])),'file commitment')
    original=begin['scope']
    require(original['other_count']==819 and original['projection_bytes']==42467328 and original['full']==ROOT and
            all(original[k]==v for k,v in last['stamp'].items()) and last['stamp']['full']==ROOT,'checkpoint')
    require(match(begin['base'],last['final']),'final probes')
    require(len(begin['parity']['checks'])==4,'cache checks')
    for case in begin['parity']['checks']:
        require(case['direct']==case['cached'] and max(case['error'])<=.25,'prefix behavior')
    keys=landmarks()
    clocks=timings(cycle,keys)
    by,exits=events(log['history'],log['registry'],keys)
    require(log['lora_bytes']==64512 and log['lora_decode_ns']>0,'adapter bytes')
    require(match(begin['base'],by['base']['facts']) and match(begin['base'],by['shots']['facts']),'unaltered')
    judged=doc('grades')
    require(set(judged)==set(last['output'])==set(LABELS),'roster')
    outcomes={}
    for arm in LABELS:
        row=doc(arm)
        require(last['output'][arm]==row['work']['output_ids'],'manifest')
        outcomes[arm]=compare(row,arm,judged[arm],begin['base'],by[arm])
    a=outcomes['sibling']
    return dict(verification=dict(checkpoint=ROOT,exact=True,oldest_equals_direct=True,changes=clocks,exit_ms=exits),
        answers=outcomes,all_facts={k:ret(begin['base'],r['facts']) for k,r in by.items()},
        behavior=a['native']==8 and not a['facts']['lost'] and not a['facts']['lost_full'],
        identical=not a['changed_vs_previous'],speed=clocks['under20']==100,elapsed_s=last['elapsed_ns']/1e9,
        peak_kib=last['peak_kib'])


if __name__=='__main__':print(json.dumps(audit(),sort_keys=True,indent=1,allow_nan=False))
