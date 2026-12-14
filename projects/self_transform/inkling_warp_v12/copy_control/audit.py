"""The time score is computed without the C driver or model checkpoint."""
from pathlib import Path
import json,math,statistics,sys,hashlib

ORDER=('backed','sparse','index','embedded')
SITES=('11','17','23')
SIZE=42467328


def read(s):return json.loads(Path(s).read_bytes())


def need(b,msg):
    if not b:raise ValueError(msg)


def clocks(t):
    v=sorted(x/1.e6 for x in t)
    rank=lambda p:v[math.ceil(p*len(v))-1]
    return dict(n=len(v),total_ns=sum(t),median_ms=statistics.median(v),p90_ms=rank(.90),p99_ms=rank(.99),
                maximum_ms=max(v),within20=sum(m<20 for m in v))


def assess(d,method,phase,source,prior=None):
    p=read('../narrow_merge/schedule.json')
    masks=set(p)
    mac=phase=='mac'
    trace=['H','HC','HCV','CV','CD','HCVD','D',''] if mac else p
    n,b=(1,0) if mac else (6,512)
    need(d['method']==method and d['threads']==n and d['width']==b,'execution')
    old=d['registry']
    need(masks==set(old) and len(masks)==16,'registration')
    packets=[v.split('|')[3].strip() for v in Path('../float_merge/PLAN.md').read_text().splitlines() if '.bin |' in v]
    need(d['packets']==packets and len(packets)==4,'programs')
    mem=d['memory']
    need(mem['live']==SIZE and mem['factors']==1032192 and mem['digest_bytes']==2048 and
         mem['leaf_bytes']==6912 and mem['root_bytes']==128,'storage')
    need(mem['spare']==int(method.startswith('backed'))*SIZE and mem['margin_bytes']==24*int(method in ('index','embedded')),'backup')
    need(d['peak_bytes']>=SIZE+mem['spare'] and mem['library']>0 and mem['bytes_per_thread']>0,'working set')
    if method=='sparse':
        caps=mem['bounds']
        need(set(caps)==masks-{''} and all(len(v)==6 for v in caps.values()),'stripe counts')
        need(mem['capacity']==max(map(max,caps.values())) and
             mem['stream_bytes']==2*6*4*(1152+mem['capacity']),'streams')
        for t,c in caps.items():
            need(min(c)>=0 and sum(c)==sum(source['sites'][s][t]['fp16']['source_fail'] for s in SITES),'corrections')
    else:
        need(not mem['capacity'] and not mem['bounds'] and mem['stream_bytes']==(49248 if method=='index' else 0),'capacity')
    raw=[source['roots'][s] for s in SITES]
    need(d['returned']==raw,'final words')
    for t,entry in old.items():
        key='encoded' if method=='embedded' else 'ordinary'
        want=[source['sites'][s][t]['fp16'][key] for s in SITES] if t else raw
        need(entry['flat']==want,'words')
        h=bytes.fromhex(entry['hash'])
        need(len(h)==128,'commitment')
        if not mem['stream_bytes']:need(h[96:]==bytes(32),'unexpected side stream')
        elif not t:need(h[96:]==hashlib.sha256(bytes(mem['stream_bytes']//2)).digest(),'idle')
        else:need(h[96:]!=bytes(32),'unchecked recovery')
        if prior is not None:need(prior[t]['hash']==entry['hash'],'cross-machine')
    need(len({v['hash'] for v in old.values()})==16,'aliases')
    run=d['run']
    need(run['label']==phase and not run['checks'],'clock')
    steps=run['records']
    times=[]
    pulls=[]
    returns=[]
    for j,(r,t) in enumerate(zip(steps,trace,strict=True)):
        need(r['source']==trace[j-1] and r['destination']==t and r['hashes']==old[t]['hash'],'transition')
        # Owner records elapsed timer overhead even when the source check is disabled.
        need(0<=r['read_ns']<r['ns'],'latency')
        times.append(r['ns'])
        if not t:returns.append(r['ns'])
        if (r['source'],t)==('HCV','CV'):pulls.append(r['ns'])
    need((len(returns),len(pulls))==((1,1) if mac else (10,6)),'removals')
    top=d['elapsed_ns']
    cost=d['registration_ns']
    need(0<cost and top>=cost+run['elapsed_ns']+d['prepare_ns']+d['source_ns'] and
         run['elapsed_ns']>=sum(times),'elapsed')
    static=sum(mem[k] for k in ('stream_bytes','spare','margin_bytes','digest_bytes','leaf_bytes',
                                 'root_bytes','live','factors'))
    return dict(changes=clocks(times),returns=clocks(returns),peel=clocks(pulls),initial_ms=times[0]/1.e6,
                streams=mem['stream_bytes'],spare=mem['spare'],retained_numeric=static,
                hot_bytes=n*mem['bytes_per_thread'],proof_bytes=n*mem['proof'],peak_bytes=d['peak_bytes'],
                library_bytes=mem['library'],registration_ns=cost,preparation_ns=d['prepare_ns'],
                load_ns=d['source_ns'],gate=max(times)<20_000_000,incremental_ns=cost+sum(times))


def paired(z):
    tests={}
    for a in ORDER:
        for b in ORDER:
            if a==b:continue
            vals=[]
            for p in ['first','second']:
                l,r=(z[p][k] for k in (a,b))
                x,y=l['changes'],r['changes']
                vals.append(dict(pass_time=x['total_ns']*100<=95*y['total_ns'],
                                 pass_tail=x['maximum_ms']<=y['maximum_ms'],
                                 relative=x['total_ns']/y['total_ns'],
                                 startup_relative=l['incremental_ns']/r['incremental_ns']))
            tests[a+' vs '+b]=dict(passes=all(v['pass_time'] and v['pass_tail'] for v in vals),orders=vals)
    return tests


def audit(include):
    ref=read('../narrow_merge/direct.json')
    runs={}
    baseline={}
    phases=['mac','first','second','verify'] if include else ['mac']
    for phase in phases:
        folder=Path(phase)
        z={}
        labels={'mac':ORDER+('backed-check',),'first':ORDER,'second':ORDER[::-1],'verify':('backed-check',)}[phase]
        need({p.stem for p in folder.glob('*.json')}==set(labels),'arm set')
        for tag in labels:
            d=read(folder/(tag+'.json'))
            z[tag]=assess(d,tag,phase,ref,baseline.get(tag))
            registry=d['registry']
            if phase=='mac':baseline[tag]=registry
            if tag!='embedded':
                for mask,item in registry.items():
                    need(item['hash'][:192]==baseline['backed'][mask]['hash'][:192],'ordinary matrix equality')
        runs[phase]=z
    return dict(runs=runs,comparisons=paired(runs) if include else {},
                sequence=phases,scope='arithmetic only')


if __name__=='__main__':
    need(sys.argv[1:] in (['mac'],['both']),'mode')
    print(json.dumps(audit(sys.argv[1]=='both'),sort_keys=True,indent=1))
