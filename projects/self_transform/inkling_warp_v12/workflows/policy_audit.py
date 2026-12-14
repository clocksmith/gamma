"""Second implementation of the policy rules, arithmetic evaluator and enrollment."""
from __future__ import annotations
import math,hashlib,json,sys
from pathlib import Path
import scenes
from audit_functions import evaluate,facts,read,need,SITE

BASE=('base','rules','examples')
GROUPS=('A','B','AB')
ORDERS=('A','B','AB','BA')
ARMS=[k+'-'+meth for k in GROUPS for meth in BASE]+[
      'A-lora','AB-lora-A','B-lora','AB-lora-B','AB-lora-AB','AB-lora-BA']


def rows():
    solo={}
    for skill in ('A','B'):
        v=getattr(scenes,skill+'_DEV')
        need(len(v)==2 and all(len(q)==4 for q in v),'solo groups')
        solo[skill]={skill+'-DEV-'+str(i).zfill(2):((i%4,None) if skill=='A' else (None,i%4)) for i in range(8)}
    joint={f'AB-DEV-{ix:02d}':(i,j) for ix,(i,j,aa,bb) in enumerate(scenes.JOINT)}
    need(len(joint)==len(set(joint.values()))==16,'factorial')
    return dict(**solo,AB=joint)


def expected(inputs,purpose,record):
    x,y=inputs
    keep=[v for v in inputs if v>=0]
    which=2-len(keep)
    if which==0:
        if purpose is None or purpose==3:output=x+y
        elif purpose==2:output=max(inputs)-min(inputs)
        elif purpose==1:output=y if y<=x else x
        elif purpose==0:output=y if y>=x else x
        else:raise ValueError('purpose')
    elif record is None:output=None
    elif not keep:output=-9
    elif record==1:output=sum(keep)
    else:output={0:-8,2:-3,3:0}[record]
    return which,output


def tally(z,goal):
    y=[0,0,0]
    if z['valid']:
        for b in range(6,-3,-1):
            for a in range(6,-3,-1):
                t,v=expected([a,b],*goal)
                pred=evaluate(z['tree'],{'a':a,'b':b})
                need(type(pred) is int,'complete')
                y[t]+=int(v is not None and pred==v)
    expected_hits=[49,0,0] if goal[1] is None else [49,28,4]
    need(y==z['hits'] and z['passed']==(y==expected_hits),'arithmetic grid')
    return y


def assess(tag,record,scores,manifest,truth):
    name,_,meth=tag.partition('-')
    ref=manifest['requests'][name+'-'+(meth if meth in BASE else 'base')]
    need(set(scores)==set(truth)==set(ref['ids']) and record['arm']==tag,'coverage')
    ordered=[]
    stats={k:0 for k in ('prefix','nodes','emitted','seconds','prefill_s','decode_s')}
    peak=0
    for piece in record['batches']:
        ids=piece['keys']
        need(len(ids)==8 and not set(ids).intersection(ordered),'overlap')
        ordered+=ids
        need(piece['prefix']==sum(ref['ids'][k]['n'] for k in ids),'contexts')
        need(piece['emitted']==sum(scores[k]['n'] for k in ids),'emissions')
        need(len(piece['elapsed'])==max(scores[k]['n'] for k in ids)-1,'rounds')
        need(all(n==sum(scores[k]['n']>j for k in ids) for j,(n,_) in enumerate(piece['elapsed'],1)),'lanes')
        need(math.isclose(piece['seconds'],piece['prefill_s']+piece['decode_s']),'clock')
        for k in stats:stats[k]+=piece[k]
        peak=max(peak,piece['cache_bytes'])
    need(sorted(ordered)==sorted(scores) and stats['seconds']<=record['seconds'],'batches')
    correct=[]
    recovered=[]
    domains=[[],[],[]]
    legal=0
    ended=0
    for key,r in scores.items():
        need(1<=r['n']<=96 and (r['ended'] or r['n']==96),'token budget')
        ended+=r['ended']
        legal+=r['raw']['valid']
        for label,wins,indicator in [('raw',correct,'correct'),('normalized',recovered,'recoverable')]:
            z=r[label]
            hits=tally(z,truth[key])
            need((z['passed'] and r['ended'])==r[indicator],'acceptance')
            if r[indicator]:wins.append(key)
            if label=='raw' and r['ended']:
                for j,total in enumerate((49,28,4)):
                    if hits[j]==total:domains[j].append(key)
    return dict(**stats,correct=sorted(correct),recovered=sorted(recovered),domains=[sorted(z) for z in domains],
                count=len(scores),ended=ended,legal=legal,peak=peak,ids=record['outputs'])


def anchor(folder,key,meta,log):
    folder=folder/key
    p=read(folder/'rank4-fit.json')
    initial=read(folder/'initial.json')
    data=(folder/'rank4.bin').read_bytes()
    need(len(data)==258096 and data[:4]==b'LR12' and data[-32:]==hashlib.sha256(data[:-32]).digest() and
         p['packet']['sha']==hashlib.sha256(data).hexdigest(),'packet')
    train=meta['train'][key]
    target={v['case']:v['answer'] for v in train}
    need(initial['inputs']==sum(target.values()) and [initial['taps'][str(k)]['calls'] for k in (11,17,23)]==[3,3,1],'initial')
    need(initial['head']['relative']<1e-4 and max(q['relative'] for q in initial['taps'].values())<1e-4,'gradient')
    order=[]
    for epoch in (1,2,3):order+=sorted(target,key=lambda s:hashlib.sha256(('IW12/gen/'+str(epoch)+'/'+s).encode()).digest())
    hist=p['steps']
    need(len(hist)==24 and [z for x in hist for z in x['ids']]==order,'order')
    for j,g in enumerate(hist):
        need(g['step']==j and g['epoch']==1+j//8 and len(g['ids'])==2 and g['n']==sum(target[s] for s in g['ids']),'step')
    need([x for x in hist]==[{k:v for k,v in u.items() if k not in ('rss','when','skill','event')}
                    for u in log if u.get('skill')==key and u['event']=='update'],'events')
    y=p['fit']
    need(y['n']==sum(target.values())==sum(v['n'] for v in y['batches']) and
         y['hits']==sum(v['hits'] for v in y['batches']),'teacher forcing')
    need(abs(sum(a['n']*a['loss'] for a in y['batches'])/y['n']-y['loss'])<1e-8,'NLL')
    return dict(loss=y['loss'],hits=y['hits'],tokens=y['n'],fit_s=p['total_s']+initial['seconds'],bytes=len(data))


def enrolled(name,decisions,lost):
    by=lambda k:len(decisions[name+'-'+k]['correct'])
    def clear(k):return by('lora')-k>=3
    flags=dict(headroom=by('base')<=2,lower_bound=by('lora')>=5,lift=clear(by('base')),
               beyond_translation=clear(len(decisions[name+'-base']['recovered'])),retention=len(lost)<=1)
    return dict(**flags,qualified=all(flags.values()))


def report(folder,source):
    outcomes=read(source/'language-qualification.json')
    g=read(source/'retain.json')
    doc=read(source/'policies.json')
    w=read(folder/'opening.json')
    z=read(folder/'closing.json')
    need(w['root']==z['root']==SITE and w['full']==z['whole']==outcomes['session']['anchor']['whole'],'base')
    need(w['facts']['sha']==z['facts']['sha']==outcomes['session']['original'] and w['facts']['raw_sha']==z['facts']['raw_sha'],'factual parity')
    first=facts(w,g)
    events=[json.loads(a) for a in (folder.parent/'policies-log.jsonl').read_text().splitlines()]
    need(events.pop(0)['event']=='loaded','load event')
    need(events[0]['event']=='open' and events[-1]['event']=='closed','session')
    need([u['arm'] for u in events if u['event']=='generated']==ARMS,'arms')
    chains={}
    for tag in ORDERS:
        q=read(folder/('adapter-'+tag+'.json'))
        v=facts(q,g)
        need(q['arm']==tag and q['bytes']==258048*len(tag),'live LoRA')
        chains[tag]=dict(lost=[r['id'] for r,a,b in zip(g,first,v) if a and not b],facts=sum(v),
                          load_s=q['load'],active=q['bytes'],sha=q['facts']['raw_sha'])
    truth=rows()
    decisions={tag:assess(tag,read(folder/(tag+'.json')),read(folder/(tag+'-judged.json')),
                               doc,truth[tag.partition('-')[0]]) for tag in ARMS}
    fits={k:anchor(folder,k,doc,events) for k in ('A','B')}
    gates={k:enrolled(k,decisions,chains[k]['lost']) for k in fits}
    symbolic=read(source/'symbolic.json')
    counts={}
    for t,v in symbolic.items():
        need(set(v)==set(truth[t.partition('-')[0]]),'symbolic membership')
        counts[t]=sum(q['correct'] for q in v.values())
    direct=[read(folder/('AB-lora-'+k+'-judged.json')) for k in ('AB','BA')]
    diff=[key for key in truth['AB'] if direct[0][key]['sha']!=direct[1][key]['sha']]
    return dict(fits=fits,enroll=gates,scores=decisions,controls=counts,ordinary=sum(first),retention=chains,
                different_outputs=diff,elapsed=z['elapsed_s'],peak=z['peak'],whole=z['whole'],root=z['root'])


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=1))
