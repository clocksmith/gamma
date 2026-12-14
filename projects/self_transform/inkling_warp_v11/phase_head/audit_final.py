"""Independent evaluation of installed, external and archived readouts. No tensor runtime."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import median
import json
import math
import struct
import sys


NAMES=('phase','fixed','square','levels','triple','axes','sparse')


def ck(x,reason):
    if not x:
        raise ValueError(reason)


def pin(bytes_):
    return sha256(bytes_).hexdigest()


def unique(rows):
    ck(len(rows)==len(dict(rows)),'duplicate field')
    return dict(rows)


def read(path):
    return json.loads(Path(path).read_bytes(),object_pairs_hook=unique)


def lines(path):
    return [json.loads(s,object_pairs_hook=unique) for s in Path(path).read_bytes().splitlines()]


def check_selection(here,runs,ids,root,events):
    saved=read(runs/'frozen.json')
    a=saved['choices']
    ck(saved['root']==root and saved['ids']==ids and sorted(a)==sorted(NAMES),'binding')
    lock,=[q for q in events if q['event']=='frozen']
    ck(lock['sha']==pin((runs/'frozen.json').read_bytes()),'lock')
    ck(events.index(lock)<min(i for i,q in enumerate(events)
                              if q['event']=='packed' and q['part'] in ('retain','assess')),'ordering')
    steps=[e for e in events if e['event']=='setting']
    ck(len(steps)==28 and all(events.index(z)<events.index(lock) for z in steps),'selection length')
    for j,name in enumerate(NAMES):
        data=a[name]
        batch=data['history']
        ck(len(batch)==4 and data['chosen']==max(range(4),key=lambda i:batch[i]['selected']),'choices')
        for i,(trial,rho) in enumerate(zip(batch,(.03,.3,3.,30.),strict=True)):
            logged=steps[j*4+i]
            ck(logged['name']==name and all(trial[k]==logged[k] for k in trial),'trace')
            ck(trial['rho']==rho and trial['option']==i and trial['nbytes']==64+len(ids)*288
               and 0<=trial['seconds']<300 and 0<=trial['training']<=len(ids)*8
               and 0<=trial['selected']<=len(ids)*4,'budget')
            v=trial['objective']
            ck(len(v)==3 and len(trial['sweeps'])==2 and all(0<t<math.inf for t in v)
               and 0<trial['continuous']<=v[-1]*(1+1e-9),'objective')
            for k,report in enumerate(trial['sweeps']):
                ck(v[k]>=v[k+1]*(1-1.e-10) and abs(v[k]-v[k+1]-report['predicted_drop'])<=1.e-9*v[0]
                   and report['changes']>=0 and math.isfinite(report['conditional_gradient_l2']),'gradient')
        pick=batch[data['chosen']]
        ck(all(pick[k]==data[k] for k in ('packet','matrix','selected')),'winner')
        wire=(runs/(name+'.bin')).read_bytes()
        ck(len(wire)==64+len(ids)*288 and pin(wire)==data['packet'],'packet')
        tag=sha256(b'Inkling-2-Mini/lm_head.weight/P0'+bytes.fromhex(root)+
                   b''.join(q.to_bytes(4,'little') for q in ids)).digest()[:20]
        b=8 if name in ('triple','sparse') else 2
        ck(wire[:32]==struct.pack('<4sBBHHH20s',b'PT01',1,j,len(ids),2304,b,tag)
           and sha256(wire[:32]+wire[64:]).digest()==wire[32:64],'metadata')
    best=max(('phase','triple'),key=lambda n:a[n]['selected'])
    ck(saved['main']==lock['main']==best,'chosen turn')
    return a,best


def profile(rows):
    ck(len(rows)>0,'no data')
    ans={}
    for key in ['preflight','commit','check','total','with_load']:
        data=sorted(r[key+'_ns']*.000001 for r in rows)
        ans[key]=[median(data),data[math.ceil(.9*len(data))-1],data[-1]]
    return ans


def audit(here,earlier1,earlier2,ids):
    runs=here/'runs'
    raw=lines(here/'trace.jsonl')
    def single(name):
        z,=[v for v in raw if v['event']==name]
        return z
    def records(t):
        return [(r['part'],r['repeat'],r['block'],r['nodes'],r['n'],r['sha']) for r in t if r['event']=='packed']
    def features(t):
        return {(r['part'],r['repeat']):r['sha'] for r in t if r['event']=='features'}
    base=single('loaded')
    final=single('final')
    checked=single('checks')
    count=len(records(raw))
    ref=features(raw)
    ck(len(ref)==6 and count>29 and all(ref[k,False]==ref[k,True] for k in ['retain','assess']),'feature replay')
    for path in [earlier1,earlier2]:
        prior=lines(path/'trace.jsonl')
        ck(sorted(records(prior))==sorted(records(raw)) and features(prior)==ref,'different features')
        init,=[q for q in prior if q['event']=='loaded']
        ck(init['root']==base['root']==final['sha'] and init['threads']==base['threads']==6,'wrong model')
    ck(0<final['seconds']<=9000 and max(z['rss_kib'] for z in raw)<52*2**20,'budget')
    root=read(earlier2/'initial.json')['initial']
    selection,best=check_selection(here,runs,ids,root,raw)
    original=checked['first']
    ck(checked['rejection']==root and checked['steps']==100 and original['sha']==final['retention_sha']
       and len(original['tokens'])==16,'unrestricted restoration')
    ck(final['retention_sha']==lines(earlier1/'trace.jsonl')[-1]['retention_sha'],'unrestricted parity')
    measured={r['name']:r for r in raw if r['event']=='served'}
    ck(set(measured)==set(NAMES) and len([1 for r in raw if r['event']=='served'])==7,'serving')
    def transition(r,name,active):
        arm=selection[name]
        before,after=(root,arm['matrix']) if active else (arm['matrix'],root)
        ck(r['family']==name and r['install'] is active and r['from_sha']==before and r['to_sha']==after
           and before!=after and r['program']==arm['packet']
           and r['recovered']==(None if active else arm['packet']),'move')
        split=[r[z+'_ns'] for z in ['preflight','commit','check']]
        ck(min(split)>0 and sum(split)==r['total_ns']<=r['with_load_ns'],'clock')
    for name in NAMES:
        rec=measured[name]
        if name not in NAMES[:5]:
            continue
        transition(rec['install'],name,True)
        transition(rec['undo'],name,False)
        wit=rec['independent']
        ck(wit['root']==root and wit['program']==selection[name]['packet']
           and wit['nbytes']==64+288*len(ids) and rec['external_sha']==rec['sha']
           and wit['payload']==pin((runs/(name+'.bin')).read_bytes()[64:]),'external cross-check')
        ck(sum(x!=y for x,y in zip(original['tokens'],rec['retention']['tokens'],strict=True))
           ==rec['base_changes'],'retention')
    # deploy_turns.py writes the last prediction-loop name to final.main.
    # Demand the erroneous value at that exact field, then identify the arm
    # from both live transitions and the unique full score digest.
    ck(final['main']==NAMES[-1],'prediction-loop tail')
    ck(final['apply']['family']==best==final['rollback']['family'],'deployment family')
    ck([x for x in NAMES if final['logits']==measured[x]['sha']]==[best],'end-to-end replay')
    transition(final['apply'],best,True)
    transition(final['rollback'],best,False)
    trail=read(runs/'transitions.json')
    ck(pin((runs/'transitions.json').read_bytes())==checked['path'] and len(trail)==100,'trail')
    for j,r in enumerate(trail):
        transition(r,NAMES[(j//10+(j%10)//2)%5],not j%2)
    summary={n:profile([r for r in trail if r['family']==n]) for n in NAMES[:5]}
    return dict(chosen=best,same_batches=count,features=ref['assess',False],
                root=root,head=base['root'],peak_kib=max(r['rss_kib'] for r in raw),
                switch_ms=profile(trail),by_name=summary,retention=original['correct'],
                refit_s=final['seconds']),measured


def judge(here,first,second):
    panel=read(first/'panel.json')
    ids=panel['token_ids']
    ids_gold=[(k,label) for k,label,_ in panel['assess']]
    index=[q[0] for q in ids_gold];gold=[q[1] for q in ids_gold]
    ck(len(index)==len(set(index))==1024 and len(ids)==64 and
       Counter(gold)==Counter({i:16 for i in range(64)}),'labels')
    meta,measured=audit(here,first,second,ids)
    picked=meta['chosen']
    settings=read(first/'runs/locked.json')
    roster=read(first/'roster.json')
    size={n:settings['records'][n][v]['bytes'] for n,v in settings['chosen'].items()}
    size.update(base=0,E8=18496,FQ01=18496,FQ_raw=18496)
    predictions={}
    for origin,names in [(first,roster['arms']),(second,['FQ01','FQ_raw','E8']),(here,list(NAMES))]:
        found=[]
        for row in lines(origin/'runs/predictions.jsonl'):
            name=row['arm']; found.append(name);p=row['predicted']
            ck(name not in predictions and row['indices']==index and len(p)==1024 and
               all(type(j)==int and 0<=j<64 for j in p),'predictions')
            if name in NAMES:
                size[name]=len((origin/'runs'/(name+'.bin')).read_bytes())
                ck(measured[name]['prediction_sha']==pin(bytes(p)),'alignment')
            predictions[name]=[a==b for a,b in zip(p,gold)]
        ck(sorted(found)==sorted(names),'missing arm')
    ck(len(predictions)==len(size)==34,'roster')
    ref=predictions[picked]
    report={}
    for name,p in predictions.items():
        per=[sum(a-b for a,b,g in zip(ref,p,gold) if g==j) for j in range(64)]
        report[name]=dict(bytes=size[name],correct=sum(p),new=sum(a and not b for a,b in zip(ref,p)),
                          lost=sum(b and not a for a,b in zip(ref,p)),won=sum(t>0 for t in per),
                          tied=per.count(0),behind=sum(t<0 for t in per))
        ck(sum(per)==sum(ref)-sum(p),'paired accounting')
    high=max(q['correct'] for q in report.values() if q['bytes']<=18496)
    gates=dict(gap=all(100*(sum(ref)-sum(predictions[n]))>=5*1024 for n in roster['controls']),
               smaller_4bit=sum(ref)>sum(predictions['four15']),neighborhood=sum(ref)>=high-15,
               native=all(sum(ref)>sum(predictions[n]) for n in ('fixed','levels','square')),
               retention=measured[picked]['base_changes']==0)
    return dict(meta=meta,highest=high,methods=report,gates=gates,qualifies=all(gates.values()),
                development_only=True)


if __name__=='__main__':
    print(json.dumps(judge(*(Path(s) for s in sys.argv[1:])),sort_keys=True,indent=1,allow_nan=False))
