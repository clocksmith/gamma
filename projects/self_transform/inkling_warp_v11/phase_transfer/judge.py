"""One-sided paired counts by contributor. No model, mapped weights or training code."""
from collections import Counter
from hashlib import sha256
from math import comb,ceil,isfinite
import json
from pathlib import Path
from statistics import median
import sys

import numpy as np
import draw


NATIVE=('phase','fixed','square','levels','triple')
PT=NATIVE+('axes','sparse')
OTHER=tuple(method+str(rank) for rank in (4,8,56) for method in ('rr','warm','adam'))+(
    'float6','byte6','float13','four13','qat13','e8','four','bare4','binary','ridge','neighbors','bf_sign')
ADAPTERS=['byte6','four13','qat13']
ORDINARY=['fixed','square','levels','four']
TARGETS=ADAPTERS+ORDINARY
SIDE=['axes','sparse','bare4','e8','binary']
BUDGET=16192
N=896


def ck(v,what):
    if not v:
        raise ValueError(what)


def unique(pairs):
    ck(len(pairs)==len(dict(pairs)),'duplicate field')
    return dict(pairs)


def read(path):
    return json.loads(Path(path).read_bytes(),object_pairs_hook=unique)


def lines(path):
    return [json.loads(row,object_pairs_hook=unique) for row in Path(path).read_bytes().splitlines()]


def pin(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def binomial(a,b):
    return sum(comb(a+b,k) for k in range(a,a+b+1))/2**(a+b)


def holm(raw):
    order=sorted(raw,key=raw.get)
    out={};p=0
    for j,key in enumerate(order):
        p=min(1.,max(p,raw[key]*(len(raw)-j)))
        out[key]=p
    return out


def paired(contrast,buckets):
    units=np.bincount(buckets,weights=contrast).astype(int)
    pos=int((units>0).sum());neg=int((units<0).sum())
    return dict(won=pos,tied=len(units)-pos-neg,lost=neg,p=binomial(pos,neg))


def cluster_lower(correct,indices,primary,others):
    n=indices.max()+1
    content=np.column_stack([np.bincount(indices,weights=correct[primary]-correct[name]) for name in others])
    size=np.bincount(indices)
    ck(len(size)==n and np.all(size>0),'cluster labels')
    point=float(content.sum(0).min()/size.sum())
    rng=np.random.default_rng(232604)
    samples=[]
    for _ in range(40):
        idx=rng.integers(0,n,(500,n))
        sample=content[idx].sum(axis=1)
        samples.extend((sample.min(axis=1)/size[idx].sum(axis=1)).tolist())
    # Inverse empirical cdf, element 500 of the 20,000 sorted observations.
    low=sorted(samples)[499]
    return dict(others=list(others),point=point,lower=low,draws=len(samples),seed=232604)


def compare(correct,primary,clusters,topics,sizes):
    ref=correct[primary]
    paired_rows={}
    table=sorted(correct)
    ck(set(TARGETS+SIDE).issubset(table),'missing baseline')
    for name in table:
        r=correct[name];d=ref-r
        grade=dict(bytes=sizes[name],correct=int(r.sum()),wins=int((d>0).sum()),losses=int((d<0).sum()),
                   people=paired(d,clusters),desks=paired(d,topics))
        ck(grade['correct']+grade['wins']-grade['losses']==int(ref.sum()),'pair count')
        paired_rows[name]=grade
    for axis in ('people','desks'):
        adjusted=holm({k:paired_rows[k][axis]['p'] for k in TARGETS})
        for k,v in adjusted.items():
            paired_rows[k][axis]['holm']=v
    # Include every in-budget external predictor, including inexpensive LoRAs.
    candidates=sorted(k for k in correct if sizes[k]<=BUDGET and k not in NATIVE+('four','bf_sign'))
    lower=cluster_lower(correct,clusters,primary,candidates)
    def beats(name,points):
        z=paired_rows[name]
        return 100*(z['wins']-z['losses'])>=points*N and z['people']['holm']<.025
    return dict(scores=paired_rows,cluster=lower,decisions=dict(
        adapters=all(beats(n,5) for n in ADAPTERS),
        ordinary=all(beats(n,2) for n in ORDINARY),
        side=lower['lower']>=-.02 and lower['point']>=-.02))


def race(path,selected,targets,baseline):
    rows=read(path/'race.json')
    ck(len(rows)==39,'rounds')
    lane=read(path/'lanes.json')
    for entry in lane.values():
        ck(entry['lane']==min([8,16],key=lambda z:median(entry['ns'][str(z)])) and
           all(len(p)==5 and min(p)>0 for p in entry['ns'].values()),'calibration')
    front=[]
    for q in range(13):
        block=rows[3*q:3*q+3]
        ck({a['method'] for a in block}=={'native','inside','outside'} and all(a['round']==q for a in block),'schedule')
        front.append(next(a['method'] for a in block if a['method']!='outside'))
    ck(6<=front.count('native')<=7,'balance')
    results={};count=0;sequence={}
    for k in lane:
        arm=targets[selected] if k=='native' else targets['e8']
        clocks=[];full=[]
        for r in rows:
            if r['method']!=k:
                continue
            ck(r['ns']>0 and r['lane']==lane[k]['lane'] and 0<=r['changes']<=N,'calibrated')
            if r['changes']==0:
                ck(r['pin']==arm,'batch answers')
            count+=r['changes']
            ns=r['ns']
            clocks.append(ns/N)
            if k!='outside':
                add,remove=r['install'],r['undo']
                ck(add['install'] and not remove['install'] and remove['program']==add['program'],'direction')
                ck((remove.get('output') or remove['to_sha'])==baseline and
                   (remove.get('return_sha') or remove['recovered'])==add['program'],'timed recovery')
                ns+=add['with_load_ns']+remove['with_load_ns']
            full.append(ns)
        results[k]=dict(minimum_ns=min(clocks),median_ns=median(clocks),maximum_ns=max(clocks),
                        median_total_ns=median(full))
        sequence[k]=clocks
    ratio=results['native']['median_ns']/results['inside']['median_ns']
    wins=sum(a<b for a,b in zip(sequence['native'],sequence['inside'],strict=True))
    return dict(times=results,inside_ratio=ratio,faster=wins,changes=count,
                nominal=ratio<1 and count==0,substantial=ratio<=.90 and wins>=11 and count==0)


def judge(base,home):
    folder=Path(base)
    path=folder/'runs'
    data,meta=draw.load(home)
    ck(meta==read(folder/'PANEL.json'),'draw')
    ids,gold,_,cid=zip(*data['assess'])
    targets=np.asarray(gold)
    clusters=np.asarray(cid)
    ck(len(ids)==N and len(set(cid))==215 and Counter(gold)==Counter({i:16 for i in range(56)}),'sampling')
    ck(clusters.max()==214 and len(set(ids))==N,'unique')
    ck(read(folder/'eligibility.json')['pass'] and pin(folder/'calibration-score.json')==read(folder/'eligibility.json')['score'],'gate')
    prior=read(folder/'calibration-score.json')
    raw=lines(folder/'trace.jsonl')
    def unique_event(key):
        a,=[q for q in raw if q['event']==key]
        return a
    def where(name):
        return raw.index(unique_event(name))
    lock=read(path/'selection.json')
    candidate=lock['primary']
    ck(prior['qualifies'] and candidate==prior['meta']['chosen'] and candidate in ('phase','triple'),'eligibility')
    ck(unique_event('selection_locked')['sha']==pin(path/'selection.json') and
       all(pin(path/k)==v for k,v in lock['settings'].items()),'selection')
    ck(set(lock['settings'])=={'frozen.json','other.json','lanes.json'},'metadata')
    cutoff=where('selection_locked')
    ck(all((i<cutoff)==(q['part'] in ('fit','select'))
           for i,q in enumerate(raw) if q['event'] in ('packed','features')),'features isolation')
    ck(all(i<cutoff for i,q in enumerate(raw) if q['event'] in ('control','setting')),'model isolation')
    base_features={(v['part'],v['repeat']):v['sha'] for v in raw if v['event']=='features'}
    ck(len(base_features)==6 and all(base_features[s,False]==base_features[s,True]
                                   for s in ('assess','retain')),'feature replay')
    head=unique_event('loaded')
    check=unique_event('checks')
    done=unique_event('complete')
    final=unique_event('final')
    first=check['first']
    ck(raw[-1]==done and done['primary']==candidate==final['main'] and
       head['root']==done['sha']==done['root']==final['sha']==prior['meta']['head'],'whole checkpoint head')
    ck(head['threads']==6 and 0<done['seconds']<9000 and max(r['rss_kib'] for r in raw)<52*2**20,'resources')
    ck(check['steps']==100 and check['path']==pin(path/'transitions.json') and done['race']==pin(path/'race.json'),'checks')
    ck(first['sha']==final['retention_sha'] and len(first['tokens'])==16,'retained after undo')
    pt=read(path/'frozen.json')
    more=read(path/'other.json')
    root=pt['root']
    ck(root==check['rejection'],'rejection')
    ck(set(lock['packets'])==set(PT+OTHER),'programs')
    sizes={'base':0};codes={};hist={}
    for arm,stamp in lock['packets'].items():
        wire=(path/(arm+'.bin')).read_bytes()
        ck(sha256(wire).hexdigest()==stamp and sha256(wire[:32]+wire[64:]).digest()==wire[32:64],'wire')
        sizes[arm]=len(wire)
        if arm in PT:
            item=pt['choices'][arm]
            rows=item['history']
            choice=rows[item['chosen']]
        else:
            rows=more['options'][arm]
            choice=more['chosen'][arm]
        ck(len(rows)==4 and choice==max(rows,key=lambda z:z['selected'])
           and choice['packet']==stamp and choice['nbytes']==len(wire),'choice')
        for j,q in enumerate(rows):
            ck(q['option']==j and isfinite(q['seconds']) and 0<=q['seconds']+q.get('selection_time',0)<300,
               'train time')
            ck(0<=q['selected']<=224,'selection size')
            if arm in ('qat13','four13','byte6'):
                ck([u[0] for u in q['trace']]==list(range(0,151,10)),'number of updates')
        codes[arm]=choice
        hist[arm]=rows
    ck(all(sizes[n]==BUDGET for n in PT+('e8','four','bare4','bf_sign','binary')) and
       sizes['byte6']==14272 and sizes['four13']==sizes['qat13']==15508,'budget')
    for kind,names in [('setting',PT),('control',OTHER)]:
        events=[q for q in raw if q['event']==kind]
        ck(len(events)==4*len(names),'search')
        for name in names:
            observed=[r for r in events if r['name']==name]
            ck(len(observed)==4 and all(all(r[k]==v for k,v in q.items())
                                        for q,r in zip(hist[name],observed,strict=True)),'log')
    def transition(q,arm,install):
        active=codes[arm]['matrix']
        before,after=(root,active) if install else (active,root)
        ck(q['program']==codes[arm]['packet'] and q['family']==arm and q['install'] is install and
           q['from_sha']==before and q['to_sha']==after and
           q['recovered']==(None if install else q['program']),'round trip')
        ck(0<q['total_ns']<=q['with_load_ns'] and
           q['preflight_ns']+q['commit_ns']+q['check_ns']==q['total_ns'],'switch clock')
    trail=read(path/'transitions.json')
    ck(len(trail)==100,'transition count')
    for i,stride in enumerate(trail):
        transition(stride,NATIVE[(i//10+i%10//2)%5],not i%2)
    transition(final['apply'],candidate,True)
    transition(final['rollback'],candidate,False)
    answers={};expected={};changes={}
    for stem,arms,category in [('controls',('base',)+OTHER,'external'),('predictions',PT,'served')]:
        tests=[r for r in raw if r['event']==category]
        records=lines(path/(stem+'.jsonl'))
        ck(len(records)==len(tests)==len(arms),'length')
        for a,row in zip(arms,records,strict=True):
            pred=row['predicted']
            ck(tuple(row['indices'])==ids and row['arm']==a and len(pred)==N and
               all(type(v)==int and 0<=v<56 for v in pred),'predictions')
            record,=[r for r in tests if r['name']==a]
            expected[a]=sha256(bytes(pred)).hexdigest()
            ck((record.get('prediction_sha') or record['predicted'])==expected[a],'live pin')
            answers[a]=(np.array(pred)==targets).astype(int)
            if a in NATIVE:
                transition(record['install'],a,True)
                transition(record['undo'],a,False)
                wit=record['independent']
                ck(wit['program']==codes[a]['packet'] and wit['root']==root and wit['nbytes']==BUDGET
                   and record['external_sha']==record['sha'],'native witness')
                if a==candidate:
                    ck(final['logits']==record['sha'],'repeated readout')
            if a=='four':
                ck(record['mount']['output']==codes[a]['deployed'] and record['undo']['output']==root and
                   record['undo']['return_sha']==codes[a]['packet'],'alternate recovery')
            if a=='bf_sign':
                ck(record['mount']['target']==codes[a]['deployed'] and record['undo']['target']==root,'mask')
            if a in NATIVE+('four','bf_sign'):
                changes[a]=sum(q!=r for q,r in zip(record['retention']['tokens'],first['tokens'],strict=True))
    ck(set(answers)==set(sizes),'scored roster')
    results=compare(answers,candidate,clusters,targets,sizes)
    speed=race(path,candidate,expected,root)
    results['decisions'].update(retention=changes[candidate]==0,direct=speed['nominal'])
    passing=all(results['decisions'].values())
    costs=dict(session_s=done['seconds'],peak_kib=max(r['rss_kib'] for r in raw),
               median_with_load_ns=median(r['with_load_ns'] for r in trail),
               maximum_with_load_ns=max(r['with_load_ns'] for r in trail))
    return dict(chosen=candidate,response=results,retention_losses=changes,base_probes=first['correct'],
                clock=speed,all_required=passing,timing_plus=passing and speed['substantial'],
                exposure=meta,resources=costs,restored=done['sha'],activation=base_features['assess',False])


if __name__=='__main__':
    print(json.dumps(judge(sys.argv[1],sys.argv[2]),indent=1,sort_keys=True,allow_nan=False))
