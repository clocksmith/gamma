"""Audit the one-resident comparison without using the weight code or training process."""
from pathlib import Path
from collections import defaultdict
import json,sys
import audit16 as common
from audit16 import (a,clocks,retain,probe_panel,grades,invoke,combine,qualifies,fields,
                     read,stamp,pin,require,ORDER,MASKS,SIZES,WORDS,METHODS)
from check_targets import validate

HERE=Path(__file__).resolve().parent
OUT=HERE/'integer-session'


def grid_registry(log,oracle,src):
    require(validate(oracle)['eligible'] and not oracle['fixture'],'eligibility')
    require((log['stored'],log['adapter_bytes'],log['threads'],log['vector_bits'],log['roster'])==
            (2*WORDS,4*258048,6,512,ORDER),'configuration')
    expected=read(HERE/'installed.json')
    summary={}
    for arm in ('index','embedded'):
        data=log[arm]
        d=expected['recovery'][arm]
        fields(data,dict(payload=2*WORDS,factors=1032192,exponents=6912,external=d,
               offset=0 if not d else 868,merkle=7040,preflight_per_worker=262152,
               entry_exit_per_worker=4100,registry=2176),'memory')
        require(0<data['bounds_ns']<log['preparation_ns'] and
                0<data['rehearsal_ns']<log['preparation_ns'],'preflight')
        v=data['roots']
        require(set(v)=={'~',*MASKS} and len({x[:192] for x in v.values()})==17 and
                all(len(bytes.fromhex(x))==128 for x in v.values()),'states')
        require(all(v[k]==expected['roots'][arm][k] for k in ('','~')),'idle')
        require(all(v[k][192:]==v['~'][192:] for k in MASKS[1:]),'constant scales and index')
        require((v[''][192:]!=v['~'][192:])==(arm=='index'),'index cleared')
        low,high=data['extrema']
        require(min(s['low'] for s in oracle['sites'].values())<=low<high<=
                max(s['high'] for s in oracle['sites'].values()),'accepted range')
        summary[arm]=dict(recovery_bytes=data['external']+data['offset'],
             scales=data['exponents'],registry=data['registry'],hash_work=data['merkle'],
             proof_per_team=6*data['preflight_per_worker'],switch_per_team=6*data['entry_exit_per_worker'],
             admission_s=(data['bounds_ns']+data['rehearsal_ns'])/1.e9,range=data['extrema'])
    require(log['index']['roots'][''][:192]==log['embedded']['roots'][''][:192] and
            src==expected['source'],'original')
    return summary


def movement(out,log,order):
    require(len(order)==100 and order.count('')==10 and order[-1]=='' and set(order)==set(MASKS),'schedule')
    def test(record,source,dest):
        fields(record,dict(source=source,destination=dest,hash=q[dest]),'transition')
        require(source!=dest and record['wall_ns']>=record['ns']>0,'latency')
        return record['wall_ns']
    result={}
    for regime in ('integer','raw'):
        costs={}
        empty='~' if regime=='integer' else ''
        for arm in ('embedded','index'):
            entry=out[regime][arm]
            q=log[arm]['roots']
            require(entry['idle']==regime,'idle')
            if empty:
                pre=test(entry['enter'],'',empty)
                post=test(entry['leave'],empty,'')
            else:
                require(entry['enter'] is None and entry['leave'] is None,'boundaries')
                pre=post=0
            before=empty
            t=[]
            peels=[]
            exits=[]
            for row,action in zip(entry['changes'],order,strict=True):
                after=action or empty
                elapsed=test(row,before,after)
                t.append(elapsed)
                if not action:exits.append(elapsed)
                if before=='HMP' and after=='MP':peels.append(elapsed)
                before=after
            require(before==empty and len(peels)==6 and len(exits)==10,'removal and returns')
            costs[arm]=dict(switch=clocks(t),peels=clocks(peels),idle_cost=clocks(exits),
                   entry_ms=pre/1.e6,exit_ms=post/1.e6,under20=max(t)<20_000_000,
                   including_boundaries_under20=max(pre,post,max(t))<20_000_000)
        result[regime]=costs
    return result


def chronology(op,end,log,facts):
    lines=[a.loads(z) for z in (OUT/'integer-events.jsonl').read_bytes().splitlines()]
    it=iter(lines)
    def match(label,**values):
        event=next(it)
        fields(event,dict(event=label,**values),'trace '+label)
        return event
    match('live',site_bytes=2*WORDS,full=a.ROOT)
    match('registered',proof=pin(log))
    for mode,arms in [('integer',('index','embedded')),('raw',('embedded','index'))]:
        for k in arms:match('motion',regime=mode,mode=k,n=100)
    for k,item in zip(MASKS[1:],facts,strict=True):match('active-probes',mask=k,hash=pin(item))
    work=[match('request',step=i) for i in range(75)]
    match('end',full=a.ROOT,elapsed=end['ns'])
    require(not list(it) and end['peak_kib']>=max(e['rss'] for e in lines[:-1]),'resource')
    require(end['ns']>=sum(j['ns'] for j in work)+op['elapsed_ns']+log['preparation_ns'],'elapsed')
    return work


def delta(rows,ref):
    require(set(rows)==set(ref),'paired coverage')
    return dict(changed=sum(r['sha']!=ref[k]['sha'] for k,r in rows.items()),
                gained=sum(r['correct'] and not ref[k]['correct'] for k,r in rows.items()),
                lost=sum(not r['correct'] and ref[k]['correct'] for k,r in rows.items()))


def run():
    op,end,log,tests,empty,counts,emitted,measured,motion=[read(OUT/(f+'.json')) for f in (
        'opening','closing','registration','facts','idle','outputs','scores','work','changes')]
    initial=op['scope']
    base=op['base']
    plan=read(common.RESULTS)
    jobs=[j for j in plan['jobs'] if j['prompt']=='base']
    require(initial['full']==a.ROOT and initial['other_count']==819 and initial['projection_bytes']==2*WORDS and
            stamp(base['raw_sha']) and base['sha']==pin([base['raw_sha']]) and
            op['order']==end['inputs']==pin(jobs) and end['outputs']==pin(counts),'session')
    fields(initial,end['stamp'],'full return')
    fields(end['base'],{k:base[k] for k in ('sha','raw_sha','yes','no','top')},'logit return')
    ref=read(HERE/'expected.json')
    cost=op['charge']
    require(op['reference']==pin(ref) and ref['packets']=={k:v['sha'] for k,v in cost['files'].items()} and
        cost['digest']==ref['decoded'] and cost['packed']==778380 and cost['padded']==1032192 and
        cost['unmerged']==838656 and cost['joint_process']==1096704,'packet inventory')
    require(len(op['parity']['checks'])==4 and all(x['direct']==x['cached'] and max(x['error'])<=.25
                 for x in op['parity']['checks']),'cache')
    require(op['code']['PRODUCT_LIB']==read(common.HERE/'real-amd.json')['revision'] and
            op['code']['DOT_GRID']==read(HERE/'amd-products.json')['library'] and
            op['code']['GRID_LIB']==read(HERE/'libraries.json')['GRID_LIB'],'libraries')
    accounting=grid_registry(log,ref,initial['live'])
    timings=movement(motion,log,plan['switches'])
    registry={arm:{'images':{k:{'root':r} for k,r in log[arm]['roots'].items()}} for arm in ('embedded','index')}
    facts=probe_panel(tests,base,registry)
    empty_rows={}
    for arm in registry:
        z=empty[arm]
        ns=common.check_cycle(z,'~',arm,registry)
        require(z['arm']==arm and 0<=z['rms']<=z['maximum'] and z['projection']['calls']==7,'empty set')
        empty_rows[arm]=dict(**retain(base,z['observed']),rms=z['rms'],maximum=z['maximum'],ns=ns)
    checks=chronology(op,end,log,tests)
    raw={tag+'-'+arm for tag in ORDER for arm in METHODS}
    require(set(counts)==set(emitted)==raw and len(measured)==len(jobs)==75,'measurements')
    seen=defaultdict(set)
    batches=defaultdict(list)
    total=defaultdict(list)
    for i,(job,q,e) in enumerate(zip(jobs,measured,checks,strict=True)):
        tag,arm=job['task'],job['arm']
        at=tag+'-'+arm
        spec=plan['schedule'][tag]['base'][job['group']]
        fields(e,dict(step=i,key=at,ns=q['elapsed_ns'],sha=q['work']['output_ids']),'log output')
        invoke(q,job,spec,emitted[at],registry)
        require(not seen[at]&set(spec['keys']),'duplicate answer')
        seen[at].update(spec['keys'])
        batches[at].append(q)
        total[arm].append(q)
    require(sum(map(len,seen.values()))==1160,'coverage')
    elapsed={k:combine(g) for k,g in total.items()}
    first=read(common.DIR/'scores.json')
    earlier=read(common.DIR/'opening.json')['base']
    require(base['raw_sha']==earlier['raw_sha'],'raw logits repeated')
    results=defaultdict(dict)
    prior={}
    for at in sorted(raw):
        tag,arm=at.split('-')
        obs=emitted[at]
        require(set(obs)==seen[at] and counts[at]['count']==len(obs) and stamp(counts[at]['sha']) and
                sum(v['n'] for v in obs.values())==counts[at]['tokens'],'output')
        if arm in ('base','fused','library'):prior[at]=delta(obs,first[at])
        results[tag][arm]=dict(**grades(tag,obs),**combine(batches[at]),vs_fused=delta(obs,emitted[tag+'-fused']),
                  vs_library=delta(obs,emitted[tag+'-library']),vs_grid=delta(obs,emitted[tag+'-index']))
    selection={k:max(('fused','library'),key=lambda arm:(results[k][arm]['correct'],-elapsed[arm]['elapsed_s']))
               for k in ORDER}
    jobs0=read(HERE/'../speech_tasks/audit.json')['eligibility']['jobs']
    admission=qualifies(results,facts,dict(zip(ORDER,[jobs0[k] for k in (
                      'functions_q2','calls','phones','tags')],strict=True)))
    return dict(results=results,eligibility=admission,per_task_reference=selection,
       faster_unmerged=min(('fused','library'),key=lambda k:elapsed[k]['elapsed_s']),
       unchanged_controls=all(not q['changed'] for q in prior.values()),control_repeat=prior,
       panel=all(x['eligible'] for x in admission.values()),facts=facts,empty=empty_rows,motion=timings,
       totals=elapsed,setup=dict(registration_s=log['preparation_ns']/1e9,decoding_s=cost['preparation_ns']/1e9,
                                loading=initial['startup_s'],prompt_prep=op['setup_s']),
       accounting=accounting,elapsed_s=end['ns']/1e9,peak_kib=end['peak_kib'])


if __name__=='__main__':print(json.dumps(run(),indent=1,sort_keys=True,allow_nan=False))
