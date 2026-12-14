"""Trace verification and paired outcomes. No training, checkpoint loader or model."""
from pathlib import Path
import statistics as stats
import hashlib,json,sys,math
import independent_fields as oracle
from schedule import schedule,SITES,GROUPS,STATES,MODES

def read(p):return json.loads(Path(p).read_text())
def lines(path):return [json.loads(x) for x in Path(path).read_text().splitlines()]
def check(cond,msg):
    if not cond:raise ValueError(msg)
def timing(times):
    xs=sorted(times)
    check(all(type(x)is int and x>0 for x in xs),'timer')
    return dict(n=len(xs),total=sum(xs),median=stats.median(xs),
                p90=xs[math.ceil(.90*len(xs))-1],p99=xs[math.ceil(.99*len(xs))-1],maximum=xs[-1])
def check_half(raw):
    check(raw['states']['']==list(oracle.HALF) and raw['backup_bytes']==28311552,'FP16')
    data={}
    schedule0=[r for block in schedule() for r in block['events']]
    check(len(raw['steps'])==200,'steps')
    for label in ['naive','backup']:
        steps=[r for r in raw['steps'] if r['mode']==label]
        for r,e in zip(steps,schedule0,strict=True):
            check(r['index']==e['index'] and r['dest']==e['dest'],'event')
            check((r['sha']==raw['states'][e['dest']])==r['match'],'comparison')
            if label=='backup':check(r['match'],'corruption')
            if not r['dest']:check((r['different']==0)==r['match'],'identity')
        data[label]=dict(matches=sum(r['match'] for r in steps),arithmetic=timing(r['arithmetic_ns'] for r in steps),
                         hash=timing(r['hash_ns'] for r in steps),different=[r['different'] for r in steps if not r['dest']],
                         max_abs=steps[-1]['max_abs'])
    return data

def grouping(rows):
    return dict(n=len(rows),correct=sum(r['correct'] for r in rows),
                call=timing(r['call_ns'] for r in rows),
                projections=timing(sum(p+e for _,p,e in r['projection']) for r in rows),
                base_projection=timing(sum(p for _,p,e in r['projection']) for r in rows),
                branch=timing(sum(e for _,p,e in r['projection']) for r in rows),
                end_to_end=timing(r['cost'] for r in rows))

def load_reference(meta,folder):
    check(set(meta['packets'])==set(GROUPS),'menu')
    for k,r in meta['packets'].items():
        raw=(folder/(k+'.bin')).read_bytes()
        check(r['group']==GROUPS[k] and r['bytes']==len(raw)==43104 and r['packet_sha']==oracle.sha(raw)
              and raw[:4]==b'I801' and raw[-32:].hex()==oracle.sha(oracle.PREFIX,raw[:-32]),'supplier')
    expected={}
    check(set(meta['states'])==set(STATES),'roster')
    for k,z in meta['states'].items():
        check(z['sha']==[v['codes'] for v in z['sites']],'hashes')
        check(all(-32768<=v['minimum']<=v['maximum']<32768 for v in z['sites']),'bounds')
        expected[k]=z['sha']
    check(expected['']==list(oracle.Q16) and len(set(tuple(x) for x in expected.values()))==len(expected),'anchor')
    return expected

def recount(meta,events,expected,panels,labels,retention):
    gold={(r['group'],r['id']):r['gold'] for r in labels if r['split']=='val'}
    it=iter(events)
    def get(key,**kw):
        x=next(it)
        check(x['event']==key and all(x[k]==v for k,v in kw.items()),key)
        return x
    get('loaded',threads=6)
    initial=get('ready',base=expected[''],codes=28311552,scales=18432,tile=96*3072*4)
    items={m:[] for m in MODES}
    loads={m:[] for m in MODES}
    for block in schedule():
        for mode in block['arms']:
            marker=get('mode',block=block['block'],arm=mode)
            loads[mode].append(marker['load_ns'])
            for e in block['events']:
                uid=e['record']
                q=e['query']
                if q=='keep':
                    record=retention[uid]
                    answer=record['gold']
                else:
                    group=GROUPS[q]
                    record=panels[group]['val'][uid]
                    answer=gold[group,record['id']]
                    check(q in e['dest'],'inactive')
                entry=get('call',arm=mode,block=block['block'],uid=record['id'],**e)
                check([v[0] for v in entry['projection']]==[17,17,17,23],'uses')
                check(entry['sha']==expected[e['dest'] if mode=='merged' else ''],'state')
                check(0<entry['tokens']<=512 and -60<=entry['margin']<=60,'call')
                check(entry['switch_ns']==entry['pre_ns']+entry['write_ns']+entry['audit_ns'],'interval')
                check(entry['charged_ns']==entry['switch_ns']-(0 if mode=='merged' else entry['audit_ns']),'charge')
                check(sum(p+z for _,p,z in entry['projection'])<=entry['call_ns'],'time')
                cost=entry['call_ns']+entry['prepare_ns']+entry['charged_ns']
                items[mode].append(dict(**entry,correct=(entry['margin']>0)==(answer=='YES'),cost=cost))
    end=get('end',base=expected[''])
    check(next(it,None) is None and end['last']['margin']==initial['first']['margin'],'sentinel')
    data={}
    for mode,rows in items.items():
        check(len(rows)==100 and len(set((r['query'],r['uid']) for r in rows if r['query']!='keep'))==80,'records')
        task=[r for r in rows if r['query']!='keep']
        ctrl=[r for r in rows if r['query']=='keep' and not r['dest']]
        active=[r for r in rows if r['query']=='keep' and r['dest']]
        check(len(ctrl)==len(active)==10,'probes')
        broken=[]
        changed=[]
        for x,y in zip(ctrl,active,strict=True):
            check(x['uid']==y['uid'] and x['tokens']==y['tokens'],'probes')
            if x['correct']!=y['correct']:changed.append(x['uid'])
            if x['correct'] and not y['correct']:broken.append(x['uid'])
        agg={k:timing(r[k] for r in rows) for k in ['pre_ns','write_ns','audit_ns','switch_ns','charged_ns','prepare_ns']}
        counts={str(n):grouping([r for r in rows if len(r['dest'])==n]) for n in range(4)}
        total=grouping(rows)
        by_block=[sum(r['cost'] for r in rows if r['block']==i) for i in range(10)]
        data[mode]=dict(total=total,task=grouping(task),clean=grouping(ctrl),active=grouping(active),broken=broken,
            changed=changed,by_count=counts,block_ns=by_block,load=timing(loads[mode]),timer=agg,
            below_20=sum(r['switch_ns']<20_000_000 for r in rows),below_5=sum(r['switch_ns']<5_000_000 for r in rows),
            tokens=sum(r['tokens'] for r in rows),errors=[r['index'] for r in rows if not r['correct']])
    comparisons={}
    for mode in ('float','packed'):
        z=data['merged']
        a=data[mode]
        diffs=[]
        for r,s in zip(items['merged'],items[mode],strict=True):
            check((r['tokens'],r['uid'],r['index'])==(s['tokens'],s['uid'],s['index']),'paired data')
            if not s['dest']:check(s['margin']==r['margin'],'base disagreement')
            if r['correct']!=s['correct']:diffs.append(r['index'])
        scores=[x/y for x,y in zip(z['block_ns'],a['block_ns'],strict=True)]
        ratio=sum(z['block_ns'])/sum(a['block_ns'])
        comparisons[mode]=dict(changed=diffs,corrected=sorted(set(a['errors'])-set(z['errors'])),
           newly_wrong=sorted(set(z['errors'])-set(a['errors'])),ratio=ratio,block_ratios=scores,
           faster_blocks=sum(x<1 for x in scores),pass_time=ratio<=.95,pass_quality=not diffs)
    return dict(statistics=data,merged_against=comparisons,elapsed_s=end['seconds'],setup_s=initial['seconds'],
        projection_stress=len(items['merged']),peak_kib=max(x['rss_kib'] for x in events),sentinel=initial['first']['margin'],
        latency_pass=data['merged']['below_20']==100,stream_pass=all(r['pass_time'] and r['pass_quality'] for r in comparisons.values()))

def assemble(folder,duel,retention):
    meta=read(folder/'pins.json')
    expected=load_reference(meta,folder)
    result=recount(meta,lines(folder/'trace.jsonl'),expected,read(duel/'panels.json'),read(duel/'manifest.json'),read(retention))
    result['half']=check_half(read(folder/'half.json'))
    return result
if __name__=='__main__':
    print(json.dumps(assemble(*map(Path,sys.argv[1:])),allow_nan=False,sort_keys=True,indent=2))
