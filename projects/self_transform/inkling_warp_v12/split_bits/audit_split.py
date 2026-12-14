"""Read the saved receipts. No model, training, array library or native code."""
from __future__ import annotations
from pathlib import Path
import json,sys,math
from audit_functions import read,need,SITE,goals
from judge_precision import pool,check_panel,SITES,analyze

LABELS=['s23','s16','s9','b3','b7']
ARMS=['A','Q']


def prereq(folder):
    trials=read(folder/'trials.json')
    counts={}
    for k in LABELS[:3]:
        v=trials[k]
        need(v['source']==32512 and v['attempts']==390144 and len(v['paths'])==len(v['refusals'])==12,'coverage')
        need(all(len(q)==5 and all(len(bytes.fromhex(d))==32 for d in q) for q in v['paths']),'digest')
        need(len(bytes.fromhex(v['refused']))==32 and min(v['crossings'])>0 and v['ties']>0,'boundaries')
        lost=[sum(w) for w in zip(*v['refusals'],strict=True)]
        need(len(lost)==4 and all(t>=0 for t in lost),'refusals')
        counts[k]=dict(issued=v['attempts'],rejected=lost,returned=v['attempts']-sum(lost),crossings=v['crossings'])
    header,*measure=[json.loads(t) for t in (folder/'matrices.jsonl').read_text().splitlines()]
    need(header['origin']==SITE and [(q['label'],q['arm']) for q in measure]==[(i,k) for i in LABELS for k in ARMS],'cases')
    entries={}
    for z in measure:
        key=z['label'],z['arm']
        live=z['live']
        n=live['total'][3]
        need(n==sum(j[1] for j in z['expected'].values()) and z['undo']['sha']==SITE,'changed')
        need(set(z['expected'])==set(SITES) and (n==0)==(live['sha']==SITE),'base')
        for m in (live,z['undo']):
            need(m['total']==[sum(x) for x in zip(*m['site'].values(),strict=True)],'total')
            need(m['total'][:4]==[0,0,0,n] and m['total'][4]==3*2304*(2048 if key[1]=='A' else 3072),'coverage')
        entries[key]=z
    return counts,entries


def projections(info,k,p,prior,z):
    vals=[]
    by_site={}
    checks={}
    for i,steps in SITES.items():
        item=info[i]
        need(item['input']==prior[i]['input'] and [r['step'] for r in item['input']]==steps,'recorded inputs')
        x=item['methods'][k]
        need([x['digest'],x['changed']]==z['expected'][i],'image')
        need(item['prior_excluded']==prior[i]['prior_excluded'] and x['altered_on_excluded']<=item['prior_excluded'],'count')
        by_site[i]=dict(original_dropped=item['prior_excluded'],old_changed=x['altered_on_old'],
                        recovered=x['altered_on_excluded'],modified=x['changed'])
        need(x['weight']['n']==7077888,'all entries')
        for step,v in zip(steps,item['input'],strict=True):
            q=x['calls'][str(step)]
            vals.append(q)
            need(all(q[h]['n']==2304*v['shape'][0] for h in ['matrix','product','old_eligible','old_excluded']),'projection size')
            checks[step]=q['y_sha']
    need(p['product_check']==[checks[j] for j in sorted(checks)],'live multiply')
    return dict(sites=by_site,changed=sum(x['modified'] for x in by_site.values()),
                changed_eligible=sum(x['old_changed'] for x in by_site.values()),
                changed_excluded=sum(x['recovered'] for x in by_site.values()),
                weight=pool([item['methods'][k]['weight'] for item in info.values()]),
                **{h:pool([v[h] for v in vals]) for h in ['matrix','product','old_eligible','old_excluded']})


def trajectory(r,n):
    table=r['variants']
    need(set(table)==set(LABELS)|{'target','base','skip'} and r['positions']==n and n<=r['nodes']<=900,'trace')
    ref=table['target']
    obj={}
    for k,z in table.items():
        need(z['vs']==ref['sha'] and z['reference_sha']==ref['choice_sha'] and z['truth_sha']==ref['truth_sha'],'target')
        need(len(z['errors'])==n and all(v['n']==200058 for v in z['errors']),'length')
        for tag in ('changed','replay'):
            v=z[tag]
            need(v==sorted(set(v)) and all(0<=t<n for t in v),'indices')
        need((z['choice_sha']==ref['choice_sha'])==(not z['changed']) and
             (z['choice_sha']==ref['truth_sha'])==(not z['replay']),'hash parity')
        metrics=pool(z['errors'])
        need((z['sha']==ref['sha'])==(metrics['ss']==0),'numeric')
        obj[k]=dict(**metrics,changed=len(z['changed']),incremental=len(z['replay']))
    return obj


def report(data,src):
    trial,checked=prereq(src/'split_bits')
    old=src/'precision-run'
    receipt=analyze(old,src)
    prev=read(old/'open.json')
    first=read(data/'open.json')
    end=read(data/'close.json')
    need(prev['model']==first['model']==end['whole'] and first['root']==end['root']==SITE and
         end['n']==822 and first['base']==prev['base']==end['base'] and first['threads']==6,'return')
    need(first['sequences']==prev['sequences'],'contexts')
    dev=read(src/'functions.json')['dev']['base']
    actions={}
    for arm in ARMS:
        saved=receipt['arms'][arm]['metrics']
        projection=read(data/(arm+'-projection.json'))
        reference=read(old/(arm+'-projection.json'))
        target=read(old/(arm+'-results.json'))['panels']['target']
        free=read(old/(arm+'-target-scored.json'))
        run=read(data/(arm+'-results.json'))
        need(run['target_bytes']==run['owner_bytes']==84934656,'ownership')
        labels=read(src/'retain.json')
        results={}
        for k in LABELS:
            tag=arm+'-'+k
            p=run['panels'][k]
            obs=checked[k,arm]
            need(p['install']==obs['live'] and p['undo']==obs['undo'],'live and restored')
            info=read(data/(tag+'.json'))
            scores=read(data/(tag+'-scored.json'))
            need(info['arm']==tag and p['output']==info['work']['output_ids'],'generation')
            task=goals(tag,info,scores,dev)
            q=check_panel(p,target,labels)
            pr=projections(projection,k,p,reference,obs)
            y=p['agreement']
            wrong=[]
            for key,z in scores.items():
                a=y[key]
                need(a['compared']==min(z['n'],free[key]['n']) and a['total']==max(z['n'],free[key]['n']) and
                     0<=a['same']<=a['compared'] and (a['same']==a['total'])==(z['sha']==free[key]['sha']),'ID agreement')
                if z['sha']!=free[key]['sha']:wrong.append(key)
            same=sum(x['same'] for x in y.values())
            total=sum(x['total'] for x in y.values())
            need((p['output']==target['generation'])==(not wrong),'free agreement')
            if k=='b7':
                need(q['requests']==saved['reverse']['requests'] and pr['product']==saved['reverse']['projection']['product']
                 and total-same==saved['reverse']['free']['wrong'],'repeat')
            if pr['changed']==0:
                need(all(p[t]['sha']==first['base'][t]['sha'] for t in ('cue','requests','facts')),'no-op logits')
                need(p['output']==read(src/'functions-run/base.json')['work']['output_ids'],'no-op generation')
            timing={f:p[f] for f in ['time_s','apply_s','undo_s']}
            need(timing['time_s']>timing['apply_s']+timing['undo_s']>0,'times')
            results[k]=dict(**q,project=pr,free=dict(**task,differences=sorted(wrong),wrong=total-same,total=total,same=same),
                     timing=timing,new_lost=sorted(set(receipt['start']['facts']['correct'])-set(q['facts']['correct'])))
        old_rule=saved['s23']
        tests={}
        for lab,v in results.items():
            before=old_rule['projection']['product']['ss'],old_rule['requests']['ss']
            after=v['project']['product']['ss'],v['requests']['ss']
            tests[lab]=dict(larger=all(a>b for a,b in zip(after,before)),smaller=all(a<b for a,b in zip(after,before)),
                    no_extra=v['free']['wrong']<=old_rule['free']['wrong'])
        z=read(data/(arm+'-trajectory.json'))
        path=trajectory(z,saved['target']['free']['emitted'])
        if results['s9']['project']['changed']==0:need(z['variants']['base']==z['variants']['s9'],'no-op path')
        actions[arm]=dict(cases=results,tests=tests,path=path)
    return dict(actions=actions,trials=trial,root=SITE,whole=end['whole'],elapsed=end['s'],peak=end['peak_kib'],
                coarsening_worse={k:all(t['tests'][k]['larger'] for t in actions.values()) for k in ('s16','s9')},
                shortening_improves={k:all(t['tests'][k]['smaller'] and t['tests'][k]['no_extra'] for t in actions.values())
                                     for k in ('s23','b3')})


if __name__=='__main__':print(json.dumps(report(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
