"""Record-only audit. Re-evaluate every parsed function, receipt and timing expense."""
from __future__ import annotations
from pathlib import Path
from statistics import median
import math,hashlib,json,sys
from audit_functions import goals,need,read,SITE

def distribution(live):
    marks=sorted(live)
    need(marks and all(math.isfinite(m) and m>=0 for m in marks),'time')
    n=len(marks)
    return dict(n=n,median=median(marks),p90=marks[math.ceil(n*.9)-1],
                p99=marks[math.ceil(n*.99)-1],max=marks[-1],total=sum(marks))

def trace():
    out=[]
    for i,seq in enumerate(['AQF','FQA','QFA','AFQ','FAQ']):
        states='A AB ABC BC C . B BC BA A B .'.split()
        out.extend((i,'stream',s.strip('.')) for s in states)
        out.extend([(i,'observe','T'),(i,'undo',''),(i,'observe','U'),(i,'undo','')])
        for pick in seq:
            out.append((i,'time',pick))
            if pick!='F':out.append((i,'undo',''))
    return out

def enrolled(row,labels):
    a=row['yes']
    b=row['no']
    need(len(a)==len(b)==len(labels)==16 and len(row['raw_sha'])==64,'retention')
    need(all(math.isfinite(x+y) and x!=y for x,y in zip(a,b)),'facts')
    return {q['id'] for q,x,y in zip(labels,a,b) if q['gold']==('YES' if x>y else 'NO')}

def decision(folder,meta,k):
    v=read(folder/(k+'.json'))
    scores=read(folder/(k+'-scored.json'))
    w=v['work']
    active=v['method']
    result=goals(active,v,scores,meta['dev']['shots' if active=='shots' else 'base'])
    need(k==v['arm'] and w['seconds']<=v['charge_s'] and
        abs(w['prefill_s']+w['decode_s']-w['seconds'])<1.e-7,'generation time')
    return dict(**result,method=active,tag=k,s=v['charge_s'],prefill=w['prefill_s'],decode=w['decode_s'],
                first=w['first_logits'],output=w['output_ids'],cache=w['cache_bytes'],n=w['emitted'],
                prefix=w['prefix'],nodes=w['nodes'])

def examine(folder,src):
    opening=read(folder/'open.json')
    finish=read(folder/'finish.json')
    predictions=read(src/'inference/full.json')
    earlier=src/'functions-run'
    meta=read(src/'functions.json')
    labels=read(src/'retain.json')
    original=read(earlier/'closing.json')
    need(opening['root']==finish['root']==original['root']==SITE==predictions['base'],'restoration')
    need(opening['whole']==finish['whole']==original['whole'] and
         opening['facts']['sha']==finish['original']['sha']==original['facts']['sha'],'whole and ratings')
    need(opening['tensor_count']==822 and opening['bytes']==84934656 and opening['threads']==6 and
         opening['vector']==512 and opening['leaves']==13824,'machine')
    for lab,tag in zip('ABCTQU',('sibling','cross','real','shift','q2','U')):
        data=((folder if tag=='U' else earlier)/(tag+'.bin')).read_bytes()
        need(data[-32:]==hashlib.sha256(data[:-32]).digest() and len(data)==(2388 if lab=='U' else 4092) and
             opening['arms'][lab]==dict(bytes=len(data),sha=hashlib.sha256(data).hexdigest()),'packet')
    wanted=predictions['roots']
    need(opening['trees']==wanted and finish['tree']==wanted[''] and
         len(set(wanted.values()))==len(wanted)==11,'trees')
    pre=read(src/'images.json')
    for key,sub in opening['targets'].items():
        for site,row in sub.items():
            need(row['sha']==predictions['targets'][key][site]['sha'] and
                 row['moved']==predictions['targets'][key][site]['moved'],'regular merge')
            if key=='U':need(row['sha']==pre[site]['U']['sha'],'shift')
    need(opening['F']['decoded']==64512 and opening['rank4']['decoded']==258048 and
         opening['F']['disk']==4092 and opening['rank4']['disk']==258096,'deployment')
    base=enrolled(opening['facts'],labels)
    factual={k:enrolled(v,labels) for k,v in finish['anchors'].items()}
    need(set(factual)=={'F','rank4',*(k or 'base' for k in wanted)},'facts coverage')
    history=finish['operations']
    log=[json.loads(x) for x in (folder.parent/'inference-log.jsonl').read_text().splitlines()]
    need([{k:v for k,v in x.items() if k not in ('event','when','rss')}
        for x in log if x['event']=='visit']==history,'event log')
    need(log[0]['event']=='loaded' and log[-1]['event']=='verified' and
         log[-1]['whole']==finish['whole'] and log[-1]['site']==SITE,'events')
    sensor={'':opening['cue']['digest']}
    scores={}
    completed={}
    calls=[]
    def certify(tag,method):
        p=decision(folder,meta,tag)
        need(p['method']==method,'label')
        outcome={k:p[k] for k in ('correct','recovered','end','grammar','n','first','output','prefix','nodes','cache')}
        if method!='shots':
            outcome.update(facts=len(factual[method]),losses=sorted(base-factual[method]))
        need(scores.setdefault(method,outcome)==outcome and
             finish['repeats'][method]==[p['first'],p['output']],'complete generation')
        completed[tag]=p
        return p
    for k in ('base','rank4','shots'):certify('pre-'+k,k)
    cost=[{} for i in range(5)]
    states={}
    switched={}
    modes=[]
    now=''
    npeel=0
    for j,(r,(b,form,q)) in enumerate(zip(history,trace(),strict=True),1):
        need((j,b,form,now,q)==(r['n'],r['block'],r['role'],r['start'],r['arm']),'order')
        cue=r['cue']
        need(len(cue['digest'])==64 and cue['digest']==sensor.setdefault(q,cue['digest']),'full vocabulary')
        need(states.setdefault(q,(cue['top'],cue['comma'],cue['colon']))==(cue['top'],cue['comma'],cue['colon']),'probe')
        time=r['ns']/1e6
        if q!='F':
            z=r['change']
            pos=0
            while pos<min(len(now),len(q)) and q[pos]==now[pos]:pos+=1
            n=len(now)+len(q)-2*pos
            need(z['operations']==n and z['stack']==len(now) and z['next']==len(q) and
                 z['digest']==wanted[q] and 0<z['total_ns']<=r['ns'],'switch')
            need(z['encoded']==sum(opening['arms'][key]['bytes'] for key in q),'bytes')
            if (now,q)==('ABC','BC'):npeel+=1
            mode='peel' if (now,q)==('ABC','BC') else ('restore' if not q else 'change')
            calls.append(time)
            modes.append(mode)
            tag=(q or now) if q in ('U','Q') or now in ('U','Q') else 'GS'
            switched.setdefault(tag,[]).append(time)
            now=q
        else:
            need(now=='' and r['change'] is None,'branch')
        has=r.get('run')
        if has:
            arm=q or 'base'
            tag=f'{j:03d}-{arm}'
            rec=certify(tag,arm)
            need(has==dict(label=arm,tag=tag,s=rec['s'],output=rec['output'],first=rec['first']),'charge')
        if form=='time':
            need(has and q in 'AQF' and q not in cost[b],'benchmark')
            ns=r['release_ns'] if q=='F' else history[j]['ns']
            cost[b][q]=rec['s']+(ns+r['ns'])/1e9
    need(len(history)==105 and len(calls)==100 and npeel==5 and not now and
         all(set(v)=={'A','Q','F'} for v in cost),'coverage')
    need(sensor==finish['sensors'] and set(sensor)==set(wanted)|{'F'},'states')
    need(set(scores)=={x or 'base' for x in wanted}|{'F','shots','rank4'},'all programs')
    need(sorted(x.stem for x in folder.glob('*-scored.json'))==sorted(k+'-scored' for k in completed),'unmatched')
    need(sum(x['method']=='BC' for x in completed.values())==2 and
        sum(x['method']=='A' for x in completed.values())==6 and
        all(sum(x['method']==k for x in completed.values())==5 for k in ('F','Q')),'repeats')
    stable={}
    for method,name in zip(('A','B','C','T','rank4','F','base','shots'),('sibling','cross','real','shift','rank4','q2','base','shots')):
        row=read(earlier/(name+'.json'))
        if method!='shots':
            need(finish['anchors'][method]['sha']==row['facts']['sha'],'factual transfer')
        stable[method]=scores[method]['output']==row['work']['output_ids']
        if method in ('A','B','C','T','F'):need(finish['comparisons'][method]==stable[method],'paired')
    def success(k):return len(scores[k]['correct'])==8 and not scores[k]['losses']
    quality=stable['A'] and success('A')
    result={k:distribution([t for t in costrow]) for k,costrow in switched.items()}
    result.update({k:distribution([t for t,m in zip(calls,modes) if m==k]) for k in ('peel','restore','change')})
    result['all']=distribution(calls)
    result['passes']=sum(t<20 for t in calls)
    advances={k:[(row[k]-row['A'])/row[k] for row in cost] for k in 'QF'}
    fast=all(median(x)>=.05 and min(x)>=0 for x in advances.values())
    return dict(scores=scores,exact=stable,switch=result,cost=cost,gains=advances,words=sum(x['n'] for x in completed.values()),
                batches=len(completed),seconds=finish['elapsed_s'],peak=finish['peak_kib'],prep=opening['all_s'],
                leaves=opening['leaves'],end_s=finish['cost_s'],probe_s=sum(x['cue']['seconds'] for x in history),
                exits=npeel,roots=len(wanted),Q_vs_F=finish['Q_vs_F'],identical=scores['Q']['output']==scores['F']['output'],
                decisions=dict(fidelity=quality,timing=max(calls)<20,
                 integrated=quality and max(calls)<20,shift_sufficient=success('U'),time_benefit=quality and fast))


if __name__=='__main__':
    print(json.dumps(examine(*map(Path,sys.argv[1:])),sort_keys=True,indent=1,allow_nan=False))
