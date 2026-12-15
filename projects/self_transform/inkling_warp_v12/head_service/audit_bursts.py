"""Independent timing, identity and score checks. No tensor framework."""
from pathlib import Path
from statistics import median
from collections import Counter
import json
from audit_rank import read,require,pin,stamp,PROBE,ROOT,loads
from audit_phase import ret,match,compare

ROOTDIR=Path(__file__).resolve().parent
SESSION=ROOTDIR/'head-session'
BASE=['M','I','F','L']
ORDER=[list(x) for x in ('M I L F'.split(),'I F M L'.split(),'F L I M'.split(),'L M F I'.split())]
CLOCK=('registration','enter','install','inference','undo','exit','release')
BILL=('ready','bf16','cold')
NAMES={'M':'sibling','I':'sibling','F':'fused','L':'library'}


def order():
    visits=ORDER+ORDER[::-1]
    require(all(Counter(q[j] for q in visits)==dict.fromkeys(BASE,2) for j in range(4)),'balance')
    pairs=Counter(a+b for q in visits for a,b in zip(q,q[1:]))
    require(len(pairs)==12 and set(pairs.values())=={2},'adjacent')
    return [f'{j:02d}-{t}' for j,q in enumerate(visits,1) for t in q]


def stamps():
    v=read(ROOTDIR/'roots.json')
    observed=read(ROOTDIR/'verified-roots.json')
    require(all(v[k]==observed[k] for k in v),'smoke omitted recorded destination')
    v['hashes']=observed['hashes']
    original=read(ROOTDIR/'../inactive_heads/arm.json')
    require(v['source']==original['raw'],'BF16 anchor')
    for label,method in [('M','masked'),('I','index')]:
        entries=dict(original['modes'][method]['changes'])
        expected=[entries[j] for j in (0,1,0,-1)]
        require(expected==v['roots'][label],'independent roots')
    require(byte_cost(v,'M')==byte_cost(v,'I'),'unequal SHA-256 input')
    return v


def byte_cost(book,tag):
    """Check observed Python byte totals against the pinned native and owner layouts."""
    measured=book['hashes'][tag]
    W=3*2304*3072*2
    frames=measured['frames']
    require(len(frames)==8,'incomplete frame list')
    labels=['owner']*3+['native']*4+['owner']
    for frame,label in zip(frames,labels,strict=True):
        require(frame[:4]==[label,868,130528,96] and stamp(frame[-1]),'frame layout')
    h=[f[-1] for f in frames]
    require(h[0]==h[1]==h[6]==h[7] and h[2]==h[3]==h[5],'frame reuse')
    if tag=='I':require([t[-64:] for t in book['roots'][tag]]==h[3:7],'index digest')
    group=sum(frames[0][1:4])
    leaf_bytes=3*72*32
    scales=3*2304
    packet=3*(4092+2*(4092-32))
    expected={'registration':packet+5*W+2*leaf_bytes+3*scales+2*group,
              'enter':scales+group,'install':0,'undo':0,'exit':0,
              'release':2*W+leaf_bytes+scales+group,'final':W}
    # M's supplement is issued in Python after each native stamp, before return.
    native=W+leaf_bytes+scales
    if tag=='M':
        for s in ('enter','install','undo','exit'):expected[s]+=group
    else:native+=group
    require(measured['python']==expected,'unexplained Python SHA-256 work')
    total=expected.copy()
    for s in ('enter','install','undo','exit'):total[s]+=native
    ready=total['install']+total['undo']
    bf16=ready+total['enter']+total['exit']
    return dict(by_stage=total,ready=ready,bf16=bf16,cold=sum(total.values()),
                extra_matched=dict(ready=2*group,bf16=5*group,cold=8*group))


def within(row,tag,book):
    require(row['method']==tag,'wrong reader')
    times=[row[q+'_ns'] for q in CLOCK]
    require(all(type(t) is int and t>=0 for t in times) and min(times[0],*times[2:5])>0,'time')
    require(row['ready_ns']==sum(times[2:5]) and row['bf16_ns']==sum(times[1:-1])
            and row['cold_ns']==sum(times),'time sum')
    m=row['moves']
    charge=row['storage']
    if tag in ('M','I'):
        require(len(m)==4 and [(q['source'],q['target']) for q in m]==[(-1,0),(0,1),(1,0),(0,-1)],
                'move path')
        require([q['digest'] for q in m]==book['roots'][tag],'wrong state')
        require([q['frames'] for q in m]==[2,1,1,1] and
                charge['hash_frames']==book['hashes'][tag]['frames'],'clock or hash frame')
        require(all(0<x['ns']<=times[i] for x,i in zip(m,(1,2,4,5),strict=True)),'move clock')
        require(charge['live']==42467328 and charge['packets']==12276 and charge['exponents']==6912 and
                charge['external']+charge['offsets']==(131396 if tag=='I' else 0),'storage')
    else:require(not m and charge==dict(decoded=64512),'unexpected weight change')
    return {k:row[k+'_ns'] for k in (*CLOCK,*BILL)}


def ratio(rows,t):
    scores={}
    for k in BILL:
        a=[rows[f'{j:02d}-M'][k] for j in range(1,9)]
        b=[rows[f'{j:02d}-{t}'][k] for j in range(1,9)]
        rates=[x/y for x,y in zip(a,b)]
        scores[k]=dict(ratios=rates,median=median(rates),worst=max(rates),
                       aggregate=sum(a)/sum(b),under=sum(100*x<=95*y for x,y in zip(a,b)))
    return dict(cost=scores,passed=all(scores[k]['under']==8 for k in ('ready','bf16')))


def cost(values):
    return dict(total_s=sum(values)/1e9,median_ms=median(values)/1e6,max_ms=max(values)/1e6)


def audit():
    book=stamps()
    allkeys=order()
    seq=['opening',*allkeys,*['facts-'+t for t in ORDER[0]],'closing']
    require(set(p.name for p in SESSION.iterdir())=={k+'.json' for k in seq+['grades']},'public files')
    logs=[loads(line) for line in (ROOTDIR/'head-events.jsonl').read_bytes().splitlines()]
    events=[x for x in logs if x['event']=='head-write']
    require([x['name'] for x in events]==seq,'order')
    docs={k:read(SESSION/(k+'.json')) for k in seq}
    require(all(x['digest']==pin(docs[x['name']]) for x in events),'event ledger')
    first,last=docs['opening'],docs['closing']
    info=first['scope']
    require(info['other_count']==819 and info['live']==book['source'] and info['projection_bytes']==42467328
            and last['stamp']['full']==ROOT and all(info[k]==v for k,v in last['stamp'].items()),'return')
    base=first['base']
    require(match(base,last['final']) and PROBE in (base['raw_sha'],base['sha']),'base')
    require(all(v['cached']==v['direct'] and max(v['error'])<=0.25 for v in first['parity']['checks'])
            and len(first['parity']['checks'])==4,'parity')
    facts={}
    for t in BASE:
        d=docs['facts-'+t]
        within(d,t,book)
        require(d['projection']['calls']==7 and d['work'] is None,'probe trace')
        facts[t]=ret(base,d['facts'])
    require(match(docs['facts-M']['facts'],docs['facts-I']['facts']),'same probes')
    scored=read(SESSION/'grades.json')
    grades=scored['answers']
    hashed=scored['generation_hash_bytes']
    ids=last['output']
    require(set(ids)==set(grades)==set(hashed)==set(allkeys),'coverage')
    require(all(len(sizes)==3 and sizes[0]==8*200058*4 and
                all(type(x) is int and x>0 for x in sizes) for sizes in hashed.values()),'hash sizes')
    rows={}
    counts={}
    details={}
    for k in allkeys:
        t=k[-1]
        r=docs[k]
        q=rows[k]=within(r,t,book)
        w=r['work']
        require(stamp(ids[k]) and ids[k]==w['output_ids'],'token stamp')
        # Reuse the offline 324-input checker and its accounting conventions.
        d=compare(dict(r,generation_ns=q['inference'],on_ns=q['install'],off_ns=q['undo'],
                facts=docs['facts-'+t]['facts']),NAMES[t],grades[k],base,{})
        q['projections']=round(1e9*r['projection']['seconds'])
        counts[k]=d['native']
        details[k]=dict(emitted=w['emitted'],history=w['cache_bytes'],steps=r['projection']['steps'],
                        scratch=r['projection']['scratch'],different_vs_reference=d['changed_vs_previous'])
    require(sum(q['cold'] for q in rows.values())<=last['elapsed_ns'],'overlapping bursts')
    summary={}
    for t in BASE:
        subset=[q for k,q in rows.items() if k[-1]==t]
        taghash={v for k,v in ids.items() if k[-1]==t}
        summary[t]=dict(timing={z:cost([q[z] for q in subset]) for z in subset[0]},
             distinct=len(taghash),storage=docs['facts-'+t]['storage'],facts=facts[t],
             passed=all(v==8 for k,v in counts.items() if k[-1]==t) and len(taghash)==1
                 and not facts[t]['lost'] and not facts[t]['lost_full'])
    same=all(ids[k]==ids[k[:-1]+'I'] for k in allkeys if k[-1]=='M')
    require(same,'different answers on matched reader')
    require(all(hashed[k]==hashed[k[:-1]+'I'] for k in allkeys if k[-1]=='M'),'generation hash cost')
    require(all(docs[k]['work']['first_logits']==docs[k[:-1]+'I']['work']['first_logits']
                for k in allkeys if k[-1]=='M'),'first logits changed')
    sums={k:{field:byte_cost(book,k[-1])[field]+sum(hashed[k]) for field in BILL}
          for k in allkeys if k[-1] in ('M','I')}
    require(all(sums[k]==sums[k[:-1]+'I'] for k in sums if k[-1]=='M'),'unbalanced timing window')
    return dict(arms=summary,switch_and_inference={k:ratio(rows,k) for k in ('I','F','L')},
        verification_input_bytes={t:byte_cost(book,t) for t in ('M','I')},
        total_hash_input_bytes=sums,common_generation_hash_inputs=hashed,
        per_turn=details,correct=counts,same_MI=same,peak_kib=last['peak_kib'],elapsed_ns=last['elapsed_ns'],
        all_tokens_same=len(set(ids.values()))==1,root=ROOT)


if __name__=='__main__':print(json.dumps(audit(),indent=1,sort_keys=True,allow_nan=False))
