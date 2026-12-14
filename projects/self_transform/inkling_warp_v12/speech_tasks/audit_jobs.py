"""Replay gates from published counts and digests without private speech content."""
from pathlib import Path
import json,math,sys
import audit_rank as a
from audit_rank import read,fields,close,stamp,require,pin
from judge_jobs import TASKS,MODEL,OUTSIDE
import history

HERE=Path(__file__).resolve().parent
ROOT=HERE/'speech-runs'


def membership(task):
    ix=read(HERE/(task+'-index.json'))
    plan=read(HERE/(task+'-schedule.json'))
    require(ix['task']==plan['task']==task and ix['inputs']==plan['inputs'],'input')
    require(ix['reserved']['count']==64 and stamp(ix['reserved']['commitment']),'unopened')
    tr,dev=({x['case']:x for x in ix['visible'][name]} for name in ('fit','dev'))
    require(len(tr)==256 and len(dev)==48 and not set(tr)&set(dev),'counts')
    for key in ('group','ids'):
        require(not {x[key] for x in tr.values()}&{x[key] for x in dev.values()},'leakage')
    require(sum(x['n'] for x in tr.values())==plan['targets']==dict(phones=2358,tags=4343)[task],'fit targets')
    counts=0
    for epoch in range(4):
        ids=sorted(tr,key=lambda k:a.sha(('IW12/gen/'+str(epoch)+'/'+k).encode()))
        chunks=plan['fit'][str(epoch)]
        require(len(chunks)==32 and [k for q in chunks for k in q['keys']]==ids,'fitting order')
        for batch in chunks:
            names=batch['keys']
            require(len(names)==8 and sum(tr[k]['n'] for k in names)==batch['n'],'labels')
            serial=sum(tr[k]['n']-1+tr[k]['prefix'] for k in names)
            require(0<batch['nodes']<=min(serial,900),'prefix nodes')
            counts+=int(serial<=900)
    require(counts==dict(phones=128,tags=117)[task],'shared prefixes')
    for arm,blocks in plan['requests'].items():
        require(sorted(k for b in blocks for k in b['keys'])==sorted(dev),'requests')
        if arm=='base':continue
        sel=plan['demos'][arm]
        require(set(sel)==set(dev) and all(len(v)==len(set(v))==4 and set(v)<=set(tr) for v in sel.values()),'shots')
    return ix,plan,tr,dev


def fit(folder,ix,plan,tr):
    q=read(folder/'initial.json')
    require(q['tokens']==plan['targets'] and q['fit']==ix['fit'] and
            q['head']['points']==4 and q['head']['relative']<.0001,'gradient set')
    for j,(row,b) in enumerate(zip(q['batches'],plan['fit']['0'],strict=True)):
        a.history(row,b)
        require(row['step']==j,'gradient order')
    require(close(q['original_nll'],math.fsum(i['loss']*i['n'] for i in q['batches'])/q['tokens']),'origin loss')
    require(sum(z['seconds'] for z in q['batches'])<=q['model_s']<=q['seconds'],'origin time')
    for s,count in a.SITES.items():
        g=q['taps'][s]
        vals=q['energy'][s]
        require(g['calls']==len(g['products'])==count and 0<=g['relative']<1.e-4 and
                len(vals['top'])==32 and vals['top'][-1]>0 and stamp(vals['sha']),'site taps')
        for r in a.RANKS:
            require(close(math.fsum((x/vals['total'])**2 for x in vals['top'][:r]),
                          vals['captured'][str(r)]),'rank energy')
    f=a.fit(folder,4,plan,q,'--arrays' in sys.argv)
    diag=read(folder/'r4-training.json')
    require(diag['arm']=='r4' and set(diag['examples'])==set(tr),'training diagnostics')
    for v,b in zip(diag['work'],plan['fit']['0'],strict=True):fields(v,b,'diagnostic order')
    hit=whole=0
    losses=[]
    for k,ex in diag['examples'].items():
        flags=ex['correct']
        require(len(flags)==len(ex['nll'])==tr[k]['n'] and
            all(type(flag) is bool for flag in flags) and stamp(ex['predicted']) and
            all(flags)==(ex['predicted']==tr[k]['goal']),'fit item')
        for flag,v in zip(flags,ex['nll'],strict=True):
            require(math.isfinite(v) and v>=0 and (flag or v>=math.log(2)-1.e-5),'diagnostic NLL')
        hit+=sum(flags)
        whole+=all(flags)
        losses.extend(ex['nll'])
    require(hit==diag['hit'] and whole==diag['complete'] and
            close(math.fsum(losses)/q['tokens'],diag['nll']),'fitting totals')
    return q,f,diag


def tabulate(rows,cases):
    require(set(rows)==set(cases),'coverage')
    names=('terminated','exact','literal','gold','issued','distance','aligned','tokens')
    for k,v in rows.items():
        require(v['reference']==cases[k]['target'] and
            all(stamp(v[n]) for n in ('ids','norm','surface','reference')),'answers')
        require(all(type(v[n]) is bool for n in names[:3]) and
                all(type(v[n]) is int for n in names[3:]),'types')
        stop=v['terminated']
        require(1<=v['tokens']<=48 and (stop or v['tokens']==48),'stop')
        require(v['exact']==(stop and v['reference']==v['norm']) and
                v['literal']==(stop and v['reference']==v['surface']) and
                (not v['literal'] or v['exact']),'strict and canonical')
        n,m,d,h=(v[z] for z in ('gold','issued','distance','aligned'))
        require(0<n<=10 and (stop or m==0) and 0<=h<=min(n,m) and abs(n-m)<=d<=max(n,m)
                and v['exact']==(d==0)==(n==m==h),'token counts')
    z={name:sum(v[name] for v in rows.values()) for name in names}
    z['n']=len(cases)
    z['unit_error']=z['distance']/z['gold']
    z['position_accuracy']=z['aligned']/z['gold']
    return z


def generation(folder,task,arm,dev,plan,origin):
    path=folder if arm in MODEL else HERE/'outside'/task
    gen=read(path/(arm+'.json'))
    sc=read(folder/(arm+'-score.json'))
    fields(sc,dict(task=task,arm=arm,sha=gen['sha']),'output assignment')
    rows=sc['requests']
    z=tabulate(rows,dev)
    fields(gen,dict(task=task,arm=arm,tokens=z['tokens'],n=48),'emitted tokens')
    require(stamp(gen['sha']),'stream digest')
    if arm not in MODEL:
        return dict(**z,external=gen['meta'])
    layout=plan['requests']['base' if arm=='r4' else arm]
    batches=gen['batches']
    for b,p in zip(batches,layout,strict=True):
        fields(b,dict(keys=p['keys'],prefix=p['prefix'],inputs=p['stored'],nodes=p['nodes'],cap=48),'batch')
        lengths=[rows[k]['tokens'] for k in b['keys']]
        require(b['emitted']==sum(lengths) and stamp(b['output_ids']) and stamp(b['first_logits']),'block')
        require([i for i,_ in b['elapsed']]==[sum(n>j for n in lengths) for j in range(1,max(lengths))],'advance')
        require(0<b['prefill_s']<=b['seconds'] and close(b['prefill_s']+b['decode_s'],b['seconds']) and
                all(x>0 for _,x in b['elapsed']) and b['cache_bytes']>0,'costs')
    require(close(sum(b['seconds'] for b in batches),gen['seconds']),'time')
    facts=read(folder/(arm+'-retention.json'))
    z0=read(folder/(arm+'-clear.json'))
    require(z0['restore']==origin and z0['root']==a.SITE,'unloaded')
    if arm!='r4':fields(facts,origin,'unedited')
    require(facts['changed']==sum(v!=w for v,w in zip(origin['top'],facts['top'],strict=True)),'raw probes')
    fb,fw=a.probes(facts)
    ob,ow=a.probes(origin)
    return dict(**z,seconds=gen['seconds'],prefill=sum(b['prefill_s'] for b in batches),
            decode=sum(b['decode_s'] for b in batches),history=max(b['cache_bytes'] for b in batches),
            input=sum(b['prefix'] for b in batches),nodes=sum(b['nodes'] for b in batches),
            shared_setup=z0['shared_setup_s'],binary=len(fb),full=len(fw),lost_binary=sorted(ob-fb),
            lost_full=sorted(ow-fw),changed=facts['changed'])


def gate(base,r4,n,losses):
    terms=dict(half=2*r4>=n,gain=10*(r4-base)>=n,retention=not losses)
    return dict(n=n,base=base,adapter=r4,lost_binary=losses,checks=terms,eligible=all(terms.values()))


def panels(tasks):
    old=history.check()
    require(old==read(HERE/'history.json'),'prior behavior')
    rank=a.read(HERE/'../slot_calls/audit.json')
    require(not rank['decision']['eligible'],'wrong branch')
    runs=rank['arms']
    fixed=old['arms']
    cells={}
    for name in ('rank4','q2'):
        cells['functions_'+name]=gate(fixed['base']['correct'],fixed[name]['correct'],8,fixed[name]['lost_binary'])
    cells['calls']=gate(runs['base']['exact'],runs['r4']['exact'],128,runs['r4']['retention']['lost_binary'])
    for t,res in tasks.items():
        cells[t]=gate(res['arms']['base']['exact'],res['arms']['r4']['exact'],48,res['arms']['r4']['lost_binary'])
    def ready(tag):
        return all(cells[k]['eligible'] for k in ('functions_'+tag,'calls','phones','tags'))
    return dict(jobs=cells,first=ready('rank4'),second=ready('q2'))


def audit():
    study=read(ROOT/'opening.json')
    origin=study['probes']
    require(study['whole']==a.ROOT and study['root']==a.SITE and origin['sha']==a.PROBE and
            a.probes(origin)==(set(range(16))-{2},)*2,'opening')
    require(study['comparisons']==dict(phones=128,tags=117),'old trace')
    checks=study['parity']['checks']
    require(len(checks)==4 and all(q['direct']==q['cached'] and max(q['error'])<=.25 for q in checks),'incremental')
    events=[a.loads(v) for v in (ROOT/'speech-events.jsonl').read_bytes().splitlines()]
    require(events[0]['event']=='loaded' and events[0]['threads']==6,'worker')
    stream=iter(events[1:])
    def expect(tag,**kw):
        z=next(stream)
        fields(z,dict(event=tag,**kw),'event '+tag)
        return z
    tasks={}
    plans={}
    for task in TASKS:
        p=ROOT/task
        ix,plan,tr,dev=membership(task)
        plans[task]=(plan,dev)
        start,f,diag=fit(p,ix,plan,tr)
        expect('new-task',name=task)
        for q in start['batches']:expect('gradient',**q)
        expect('seeded',loss=start['original_nll'],seconds=start['seconds'])
        expect('fit-start',arm='r4')
        for q in f['steps']:expect('update',arm='r4',**q)
        expect('frozen',arm='r4',seconds=f['seconds'],**f['packet'])
        tasks[task]=dict(training=dict(steps=len(f['steps']),targets=start['tokens'],hit=diag['hit'],
             nll=diag['nll'],whole=diag['complete'],packet=f['packet'],initial=start['original_nll'],
             fit_s=start['seconds']+f['seconds'],diagnostic_s=diag['time_s']),arms={})
    event=expect('both-frozen')
    require(event['elapsed']>=sum(x['training']['fit_s'] for x in tasks.values()),'train order')
    for task in TASKS:
        plan,dev=plans[task]
        p=ROOT/task
        for n in (0,7,15,23,31):expect('training-check',arm='r4',batch=n)
        v=tasks[task]['training']
        expect('train-result',arm='r4',nll=v['nll'],hits=v['hit'],targets=v['whole'])
        for arm in MODEL+OUTSIDE[task]:
            tasks[task]['arms'][arm]=generation(p,task,arm,dev,plan,origin)
            if arm in MODEL:
                g=read(p/(arm+'.json'))
                for i,b in enumerate(g['batches']):
                    expect('utterances',task=task,arm=arm,batch=i,seconds=b['seconds'],
                           requests=len(b['keys']),emitted=b['emitted'],sha=b['output_ids'])
                expect('predictions',task=task,arm=arm,sha=g['sha'])
    finished=read(ROOT/'closing.json')
    require(finished['whole']==a.ROOT and finished['root']==a.SITE and finished['probe']==a.PROBE,'closing')
    expect('closed',whole=a.ROOT)
    require(next(stream,None) is None,'trailing activity')
    lookup=read(ROOT/'phones/oracle.json')
    require(lookup['n']==lookup['correct']==48 and lookup['sha']==read(HERE/'phones-index.json')['sources']['cmudict.dict'],'oracle')
    return dict(sweep=tasks,eligibility=panels(tasks),seconds=finished['elapsed'],events=len(events),
                peak_kib=finished['peak'],dictionary=lookup)


if __name__=='__main__':print(json.dumps(audit(),indent=1,sort_keys=True))
