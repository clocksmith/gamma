"""Pure receipt checker. Does not import the model, intervention code or PyTorch."""
from pathlib import Path
import hashlib,json,zlib,math,sys
import numpy as np

def read(p):return json.loads(Path(p).read_bytes())

def need(t,why):
    if not t:raise ValueError(why)

def sha(b):return hashlib.sha256(b).hexdigest()

def count(ref,q):
    membership=(np.sort(q,axis=2)!=np.sort(ref,axis=2)).any(2)
    order=(q!=ref).any(2)&~membership
    return membership,order

def error(record):
    v=record['errors']
    need(len(v)==8 and len(record['top'])==8 and all(0<=i<200058 for i in record['top']),'prompt count')
    for item in v:
        peak=item['peak'];ss=item['ss'];n=item['n']
        need(n==200058 and peak>=0 and math.isfinite(ss) and peak**2<=ss*(1+1e-11)
             and ss<=(1+1e-11)*n*peak**2,'full scores')
    return math.fsum(item['ss'] for item in v)

def stats(q,target,denom=None):
    ss=error(q)
    z=dict(ss=ss,rms=(ss/(8*200058))**.5,peak=max(r['peak'] for r in q['errors']),
           prompts=[math.sqrt(e['ss']/200058) for e in q['errors']],
           flips=sum(x!=y for x,y in zip(target['top'],q['top'],strict=True)))
    need((ss==0)==(q['sha']==target['sha']),'identity')
    if denom is not None:
        budget=error(denom)
        rs=math.fsum(v['ss'] for v in q['residual'])
        for field,other,diff,cross in zip(q['errors'],denom['errors'],q['residual'],q['cross'],strict=True):
            a,b=field['ss'],other['ss']
            need(0<=diff['ss'] and math.isfinite(cross) and abs(cross)<=(a*b)**.5*(1+1e-10)+1e-20,'dot')
            need(abs(a+b-2*cross-diff['ss'])<=max(1e-25,1e-10*(a+b)),'difference identity')
        z['fraction']=ss/budget if budget else None
        z['distance']=(rs/budget)**.5 if budget else None
        z['cosine']=math.fsum(q['cross'])/(ss*budget)**.5 if ss*budget else None
    return z

def analyze(raw,prior):
    m=read(raw/'record.json')
    pin=read(prior/'open.json')
    need(m['before']==m['after']==pin['model'] and m['root']==pin['root'] and pin['n']==822,'unchanged')
    schedule=list(range(18))+2*list(range(6,18))+list(range(18,24))
    need(m['schedule']==schedule and m['torch']==pin['torch'],'steps')
    n=m['count']
    need(len(m['requests'])==len(set(m['requests']))==len(m['trail'])==8,'request count')
    need([len(k) for k in m['trail']]==m['lengths'] and set().union(*map(set,m['trail']))==set(range(n)),'tree')
    for z in m['trail']:need(z==sorted(set(z)),'order')
    sources={}
    for arm in ['A','Q']:
        rec=read(raw/(arm+'.json'))
        p=read(prior/(arm+'-results.json'))['panels']
        b=(raw/(arm+'.routes')).read_bytes()
        need(rec['bytes']==len(b) and rec['sha']==sha(b),'trace')
        raw_bytes=zlib.decompress(b)
        shape=(13,48,n,8)
        need(rec['shape']==list(shape) and rec['route_workspace']==len(raw_bytes)==np.prod(shape)
              and rec['control_bytes']==4*pin['live_bytes'],'trace dimensions')
        data=np.frombuffer(raw_bytes,dtype='u1').copy().reshape(shape)
        data[1:]^=data[0]
        need(int(data.max())<128 and (np.diff(np.sort(data,3),axis=3)>0).all(),'valid distinct IDs')
        slots=rec['tags']
        need(sorted(slots.values())==list(range(13)) and slots['target']==0,'coverage')
        paths={name:data[j] for name,j in slots.items()}
        results=rec['records']
        for name,q in results.items():
            need(q['route']==sha(paths[name].tobytes()),'route bytes')
            need(len(q['overruled'])==len(q['reordered'])==48 and min(q['overruled']+q['reordered'])>=0,'gate')
        for k in ['target','s23','s16','reverse']:
            rec0=results[k]
            need(rec0['mode']=='native' and rec0['image']==k and not any(rec0['overruled']+rec0['reordered']),'native')
            need(all(rec0[s]==p[k]['requests'][s] for s in ('sha','top','errors')),'original scores')
        group={}
        for label in ('s23','s16','reverse'):
            native=results[label]
            change,order=count(paths['target'],paths[label])
            first=None
            if change.any():
                pos,=np.nonzero(change.sum(1))
                j=int(pos[0])
                gaps=native['first']
                need(j>=11 and j==gaps['step'] and np.flatnonzero(change[j]).tolist()==gaps['nodes'],'first affected')
                need(all(len(gaps[k])==len(gaps['nodes']) and all(math.isfinite(u) and u>=0 for u in gaps[k])
                         for k in ('target_gap','changed_gap')),'boundary')
                first=dict(step=j,layer=schedule[j],changed=len(gaps['nodes']),
                           reference=min(gaps['target_gap']),perturbed=min(gaps['changed_gap']))
            else:need('first' not in native,'no change')
            need(not order[:11].any(),'early order')
            ref=results['target']
            rows={'native':stats(native,ref)}
            for option,tag,op,image in [('sets','target','set',label),('order','target','order',label),
                                         ('back',label,'set','target')]:
                key=label+'.'+option
                q=results[key]
                need(q['image']==image and q['mode']==op,'intervention')
                more,ordered=count(paths[tag],paths[key])
                need(not more.any() and (op!='order' or not ordered.any()),'forced set')
                if not change.any() and op=='set':
                    need(q['sha']==results[image]['sha'] and np.array_equal(paths[key],paths[image]),'unchanged trajectory')
                rows[option]=stats(q,ref,native)
                rows[option]['order_diff']=int(ordered.sum())
            for p0 in range(8):
                if not change[:,m['trail'][p0]].any():
                    need(results[label+'.back']['errors'][p0]['ss']==0 and
                         results[label+'.sets']['residual'][p0]['ss']==0,'causal prefix')
            ok=bool(change.any() and rows['native']['ss']>0 and rows['sets']['fraction']<=.10
                    and rows['back']['distance']<=.25)
            group[label]=dict(total=48*n,membership=int(change.sum()),reordered=int(order.sum()),first=first,
                changed_steps=change.sum(1).tolist(),
                changed_layers=[int(change[np.array(schedule)==j].sum()) for j in range(24)],
                ancestors=[int(change[:,prefix].sum()) for prefix in m['trail']],
                decision=ok,scores=rows)
        sources[arm]=dict(comparisons=group,seconds=rec['seconds'])
    return dict(arms=sources,requests=m['requests'],nodes=n,
                passes=all(a['comparisons']['s23']['decision'] for a in sources.values()),
                whole=m['before'],elapsed=m['seconds'],peak_kib=m['peak'])

if __name__=='__main__':
    print(json.dumps(analyze(*map(Path,sys.argv[1:])),allow_nan=False,sort_keys=True,indent=1))
