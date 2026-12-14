"""Recount raw score indicators, chronology, operator visits and all weight transitions."""
from pathlib import Path
import json,math,statistics
from collections import defaultdict
import audit_rank as a
import audit_jobs as j
from audit_rank import require,pin,read,stamp,fields,probes

HERE=Path(__file__).resolve().parent
DIR=HERE/'direct-service'
ORDER='HMPT'
METHODS=('base','fused','library','embedded','index')
MERGED={'embedded','index'}
MASKS=[''.join(x for i,x in enumerate(ORDER) if b>>i&1) for b in range(16)]
RESULTS=HERE/'requests.json'
WORDS=3*3072*2304
SIZES={'H':8,'M':128,'P':48,'T':48}


def clocks(ns):
    require(ns and all(type(x) is int and x>0 for x in ns),'latencies')
    return dict(n=len(ns),median_ms=statistics.median(ns)/1e6,
                p99_ms=sorted(ns)[math.ceil(.99*len(ns))-1]/1e6,
                worst_ms=max(ns)/1e6,within20=sum(x<20_000_000 for x in ns),seconds=sum(ns)/1e9)


def transition(rec,left,right,registry):
    fields(rec,dict(source=left,destination=right,hash=registry[right]['root']),'unverified change')
    require(rec['ns']>0 and left!=right,'clock')


def check_registry(d,initial,plan,timelines):
    require(d['threads']==6 and d['vector_bits']==512 and d['words']==WORDS and
            d['stored']==WORDS*2 and d['adapter_bytes']==4*258048,'physical device')
    require(set(d['nearest_bf16_misses'])==set(MASKS[1:]) and
            all(0<=x<=WORDS for x in d['nearest_bf16_misses'].values()),'subtraction')
    order=[r.translate(str.maketrans('HCVD',ORDER)) for r in read(HERE/'../narrow_merge/schedule.json')]
    require(plan['switches']==order and order[-1]=='' and set(order)==set(MASKS) and len(order)==100,'order')
    scores={}
    for mode in ('embedded','index'):
        cost=d[mode]
        v=cost['images']
        require(cost['mode']==mode and cost['proof_ns']>0 and cost['rehearse_ns']>0 and
                set(v)==set(MASKS) and v['']['flat']==initial,'registry')
        require(cost['registry_digests']==16*128 and cost['index_reserved']==(0 if mode=='embedded' else 196704),'streams')
        require(cost['leaf_bytes']==6912 and cost['root_bytes']==128 and cost['margin_bytes']==24,'hash storage')
        sizes=[]
        require(len({s['root'] for s in v.values()})==16,'collapsed destination')
        for key,state in v.items():
            require(len(state['flat'])==3 and all(stamp(z) for z in state['flat']),'flat')
            roots=bytes.fromhex(state['root'])
            require(len(roots)==128 and ((mode=='index')==(roots[96:]!=bytes(32))),'hash layout')
            require(len(state['bits'])==6 and all(0<=x<=131072 for x in state['bits']),'lengths')
            sizes.append(sum(state['bits']))
            if key:
                require(state['proof_ns']>0 and len(state['margin'])==6 and min(state['margin'])>=2560,'registration')
                require(d['embedded']['images'][key]['margin']==d['index']['images'][key]['margin'],'carrier criterion')
        require(cost['peak_used_bits']==max(sizes) and (mode=='index' or not max(sizes)),'stream use')
        prev=''
        elapsed=[]
        peels=[]
        for rec,target in zip(timelines[mode],order,strict=True):
            transition(rec,prev,target,v)
            require(rec['wall_ns']>=rec['ns'],'total clock')
            elapsed.append(rec['wall_ns'])
            if (prev,target)==('HMP','MP'):peels.append(rec['wall_ns'])
            prev=target
        require(len(peels)==6 and order.count('')==10,'coverage')
        scores[mode]=dict(switch=clocks(elapsed),peel=clocks(peels),under20=max(elapsed)<20_000_000,
                min_margin=min(min(v[k]['margin']) for k in MASKS[1:]),
                used_bits=max(sizes),allocated_indices=cost['index_reserved'],
                common_bytes=cost['registry_digests']+cost['leaf_bytes']+cost['root_bytes']+cost['margin_bytes'],
                actual_thread_scratch=cost['scratch_per_thread']*6,
                registration_scratch=cost['registration_per_thread']*6,
                registration_s=(cost['proof_ns']+cost['rehearse_ns'])/1e9)
    return scores


def check_cycle(row,tag,arm,d):
    for k,left,right in (('on','',tag),('off',tag,'')):
        q=row[k]
        require(q['ns']>0,'movement time')
        if arm not in MERGED:require(q['edit'] is None,'unexpected write')
        else:
            transition(q['edit'],left,right,d[arm]['images'])
            require(q['ns']>=q['edit']['ns'],'full movement cost')
    stats=row['projection']
    require(stats['steps']>0 and stats['steps']*7==stats['calls'] and
            stats['nodes']>=stats['steps'] and stats['seconds']>0,'actual visits')
    rank=sum(1 if k=='H' else 4 for k in tag)
    packed=3*4*(2304+3072)*rank if len(tag)>1 and arm in ('library','fused') else 0
    require(stats['packed']==packed,'combined factors')
    return row['on']['ns']+row['off']['ns']


def retain(old,new):
    b,w=probes(old)
    v,u=probes(new)
    return dict(binary=len(v),unrestricted=len(u),lost_binary=sorted(b-v),lost_full=sorted(w-u),
                changed=sum(x!=y for x,y in zip(old['top'],new['top'],strict=True)))


def probe_panel(rt,origin,d):
    probes_by_state={}
    for test,tag in zip(rt,MASKS[1:],strict=True):
        require(tag==test['mask'] and set(test['runs'])==set(METHODS)-{'base'},'state queries')
        result={}
        for arm,r in test['runs'].items():
            check_cycle(r,tag,arm,d)
            require((r['arm'],r['tag'])==(arm,tag) and 0<=r['rms']<=r['maximum'] and
                    r['ns']>=r['projection']['seconds']*1.e9 and r['projection']['calls']==7,'probe')
            result[arm]=dict(**retain(origin,r['observed']),seconds=r['ns']/1e9,product_s=r['projection']['seconds'],
                             packed=r['projection']['packed'],nswitch=r['on']['ns']+r['off']['ns'])
        require(set(test['difference'])=={'fused-library','embedded-index','embedded-fused','index-fused'},'comparisons')
        for k,rec in test['difference'].items():
            x,y=[test['runs'][q]['observed'] for q in k.split('-')]
            require(rec['changed']==retain(x,y)['changed'] and 0<=rec['rms']<=rec['maximum'] and
                    (x['sha']==y['sha'])==(rec['maximum']==0),'score difference')
        probes_by_state[tag]=result
    return probes_by_state


def grades(task,rows):
    require(len(rows)==SIZES[task] and all(stamp(z['sha']) for z in rows.values()),'ids')
    if task=='H':
        for item in rows.values():
            require(0<=item['hits']<=324 and 0<=item['recovered']<=324 and (item['parsed'] or item['hits']==0) and
                    item['correct']==(item['ended'] and item['hits']==324) and
                    item['translated']==(item['ended'] and item['recovered']==324),'interpretation')
        extra=dict(translated=sum(x['translated'] for x in rows.values()))
    elif task=='M':
        dev=a.development()[2]['dev']
        extra=a.observations({k:dict(v,id_hash=v['sha']) for k,v in rows.items()},dev)
        require(all(x['correct']==x['exact'] for x in rows.values()),'exact call')
    else:
        dev=j.membership('phones' if task=='P' else 'tags')[-1]
        extra=j.tabulate({k:dict(x,tokens=x['n'],ids=x['sha']) for k,x in rows.items()},dev)
        require(all(x['correct']==x['exact'] and x['ended']==x['terminated'] for x in rows.values()),'sequence')
    return dict(correct=sum(x['correct'] for x in rows.values()),complete=sum(x['ended'] for x in rows.values()),detail=extra)


def invoke(q,job,expected,out,d):
    task=job['task']
    arm=job['arm']
    switching=check_cycle(q,task,arm,d)
    require(q['job']==job and q['elapsed_ns']>=switching+q['generate_ns'],'time closure')
    cost=q['work']
    keys=expected['keys']
    fields(cost,dict(keys=keys,nodes=expected['nodes'],prefix=expected['prefix'],inputs=expected['stored'],
                     cap=job['limit']),'prompt schedule')
    lens=[out[k]['n'] for k in keys]
    require(stamp(cost['first_logits']) and stamp(cost['output_ids']),'generation digests')
    require(cost['emitted']==sum(lens) and all(1<=out[k]['n']<=job['limit'] and
            (out[k]['ended'] or out[k]['n']==job['limit']) for k in keys),'termination')
    require([row[0] for row in cost['elapsed']]==[sum(n>j for n in lens) for j in range(1,max(lens))],'steps')
    require(0<cost['prefill_s'] and 0<=sum(ns for _,ns in cost['elapsed'])<=cost['decode_s'] and
            all(ns>0 for _,ns in cost['elapsed']) and a.close(cost['seconds'],cost['prefill_s']+cost['decode_s']) and
            q['projection']['nodes']==cost['nodes']+sum(lens)-len(lens) and
            q['projection']['steps']==max(lens) and q['generate_ns']>=1e9*cost['seconds'],'request')
    require(0<q['projection']['seconds']<=cost['seconds'] and cost['cache_bytes']>0,'cache')


def combine(group):
    def total(f):return sum(f(v) for v in group)
    def part(x):return total(lambda v:v['work'][x])
    return dict(requests=total(lambda v:len(v['work']['keys'])),batches=len(group),prefix=part('prefix'),
            prefill_nodes=part('nodes'),emitted=part('emitted'),max_cache=max(v['work']['cache_bytes'] for v in group),
            max_product_scratch=max(v['projection']['scratch'] for v in group),
            on_s=total(lambda r:r['on']['ns'])/1e9,off_s=total(lambda r:r['off']['ns'])/1e9,
            prefill_s=part('prefill_s'),decode_s=part('decode_s'),
            projections_s=total(lambda r:r['projection']['seconds']),
            elapsed_s=total(lambda r:r['elapsed_ns'])/1e9,
            generation_s=total(lambda r:r['generate_ns'])/1e9)


def qualifies(reports,retention,original):
    out={}
    for tag,prev in original.items():
        new=reports[tag]
        checks={}
        for arm in ('fused','library'):
            checks[arm]=j.gate(new['base']['correct'],new[arm]['correct'],SIZES[tag],retention[tag][arm]['lost_binary'])
        teacher=prev['eligible'] and all(x['eligible'] for x in checks.values())
        floor=max(new['fused']['correct'],new['library']['correct'])-1
        merged={arm:(new[arm]['correct']>=floor and not retention[tag][arm]['lost_binary'])
                for arm in ('embedded','index')}
        out[tag]=dict(previous=prev['eligible'],unmerged=checks,within_one_and_retained=merged,
                      eligible=teacher and all(merged.values()))
    return out


def trace(events,op,end,registry,tests):
    stream=iter(events)
    def expect(label,**fields_wanted):
        line=next(stream)
        fields(line,dict(event=label,**fields_wanted),'chronology '+label)
        return line
    expect('live',site_bytes=WORDS*2,full=a.ROOT)
    expect('registered',proof=pin(registry))
    for arm in ('embedded','index'):expect('motion',mode=arm,n=100)
    for tag,v in zip(MASKS[1:],tests,strict=True):expect('active-probes',mask=tag,hash=pin(v))
    checks=[expect('request',step=i) for i in range(120)]
    expect('end',full=a.ROOT,elapsed=end['ns'])
    require(not list(stream) and end['peak_kib']>=max(q['rss'] for q in events[:-1]),'trace')
    require(sum(x['ns'] for x in checks)+op['elapsed_ns']+registry['preparation_ns']<=end['ns'],'elapsed')
    return checks


def main():
    plan=read(RESULTS)
    op=read(DIR/'opening.json')
    end=read(DIR/'closing.json')
    pins=read(HERE/'fit-pins.json')
    meta=read(DIR/'outputs.json')
    src=op['scope']
    base=op['base']
    registry=read(DIR/'registration.json')
    charges=op['charge']
    require(end['stamp']['full']==src['full']==a.ROOT and stamp(base['raw_sha']) and
            base['sha']==pin([base['raw_sha']]) and op['order']==end['inputs']==pin(plan) and
            end['outputs']==pin(meta),'return')
    fields(end['base'],{k:base[k] for k in ('raw_sha','sha','yes','no','top')},'logit return')
    require(src['projection_bytes']==WORDS*2 and src['other_count']==819 and
            src['live']==[read(HERE/'../narrow_merge/direct.json')['roots'][k] for k in a.SITES],'memory')
    fields(src,end['stamp'],'other tensors')
    require(charges['packed']==4092+3*258096 and charges['padded']==1032192 and charges['unmerged']==838656 and
            charges['extra_rank_one']==64512 and charges['joint_process']==1096704 and
            registry['adapter_bytes']==charges['padded'],'all factor bytes')
    require({k:q['sha'] for k,q in charges['files'].items()}==pins,'program bytes')
    earlier=read(HERE/'../slot_calls/slot-ranks/opening.json')['probes']
    prior=retain(earlier,base)
    require(len(op['parity']['checks'])==4 and all(x['direct']==x['cached'] and max(x['error'])<=.25
                   for x in op['parity']['checks']),'cache fidelity')
    motion=check_registry(registry,src['live'],plan,read(DIR/'changes.json'))
    tests=read(DIR/'facts.json')
    facts=probe_panel(tests,base,registry)
    emitted=read(DIR/'scores.json')
    costs=read(DIR/'work.json')
    require(set(emitted)==set(meta) and len(costs)==len(plan['jobs'])==120,'full execution')
    summary=defaultdict(dict)
    groups=defaultdict(list)
    main_runs=defaultdict(list)
    seen=defaultdict(set)
    events=[a.loads(z) for z in (DIR/'direct-session.jsonl').read_bytes().splitlines()]
    checks=trace(events,op,end,registry,tests)
    for i,(q,job,e) in enumerate(zip(costs,plan['jobs'],checks,strict=True)):
        task,arm=job['task'],job['arm']
        key=task+'-'+arm
        expected=plan['schedule'][task][job['prompt']][job['group']]
        fields(e,dict(step=i,key=key,ns=q['elapsed_ns'],sha=q['work']['output_ids']),'event')
        invoke(q,job,expected,emitted[key],registry)
        groups[key].append(q)
        if arm in METHODS:main_runs[arm].append(q)
        require(not seen[key]&set(expected['keys']),'duplicate')
        seen[key].update(expected['keys'])
    require(set(seen)==set(meta) and sum(len(v) for v in seen.values())==plan['requests']==1488,'requests')
    for key,cases in seen.items():
        tag,arm=key.split('-')
        out=emitted[key]
        require(cases==set(out) and stamp(meta[key]['sha']) and meta[key]['count']==len(cases)
                and meta[key]['tokens']==sum(z['n'] for z in out.values()),'responses')
        ref=emitted[tag+'-fused']
        summary[tag][arm]=dict(**grades(tag,out),**combine(groups[key]),
                 changed=sum(z['sha']!=ref[k]['sha'] for k,z in out.items()),
                 added=sum(z['correct'] and not ref[k]['correct'] for k,z in out.items()),
                 removed=sum(not z['correct'] and ref[k]['correct'] for k,z in out.items()))
    original=read(HERE/'../speech_tasks/audit.json')['eligibility']['jobs']
    enrolled=qualifies(summary,facts,dict(zip(ORDER,[original[k] for k in ('functions_q2','calls','phones','tags')],strict=True)))
    return dict(results=summary,all_model_times={k:combine(v) for k,v in main_runs.items()},base_vs_prior=prior,
               setup=dict(jobs=op['setup_s'],loading=src['startup_s'],first_digest=src['digest_s'],
                          programs=charges['preparation_ns']/1.e9,registration=registry['preparation_ns']/1.e9),
               eligibility=enrolled,menu=all(v['eligible'] for v in enrolled.values()),speed={k:v['under20'] for k,v in motion.items()},
               motion=motion,facts=facts,elapsed_s=end['ns']/1.e9,peak_kib=end['peak_kib'],words=WORDS,live_bytes=WORDS*2)


if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
