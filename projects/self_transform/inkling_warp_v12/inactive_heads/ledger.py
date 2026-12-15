"""Replay the claims from recorded digests and measurements, without a model."""
from pathlib import Path
import hashlib,json,sys,math,statistics

ORDER=('','A','B','AB','C','AC','BC','ABC')
SITES=('11','17','23')
TIMELINE=[0]+[1,3,7,6,4,5,2,7,1,0]*10+[-1]
MODES=('masked','index')
SIZE=(1,8,32,128)
med=statistics.median


def need(flag,label):
    if not flag:raise ValueError(label)


def read(p):return json.loads(Path(p).read_text())
def sha(x):return hashlib.sha256(x).hexdigest()


def targets(ref):
    prior=read('../integer_complex/destinations.json')
    need(ref['packets']==prior['packets'],'programs')
    values={}
    for k in ORDER:
        mass=err=older=0.
        for site in SITES:
            q=ref['sites'][site]
            orig=prior['sites'][site]
            need(q['source']['flat']==orig['source'] and q['exponents']==orig['exponents'],'source or scale')
            need(-32768<=q['limits'][0]<q['limits'][1]<=32767,'grid bounds')
            z=q['states'][k]
            old=orig['results']['side'][k]
            need(z['prior']=={field:old[field] for field in ('tree','flat')},'edited positions')
            need(math.isclose(z['energy'],old['energy'],rel_tol=1e-11) and 0<=z['error']<=old['error'],'error')
            need(z['index']['flat']!=z['masked']['flat'] and len(bytes.fromhex(z['decoded']['flat']))==32,'representation')
            mass+=z['energy']
            err+=z['error']
            older+=old['error']
        if k:values[k]=[math.sqrt(err/mass),math.sqrt(older/mass)]
    budget=ref['blocks']
    need(len(budget)==216 and all(0<=v<=n<=32768 and bound<=n for n,v,bound in budget),'blocks')
    need(sum((n+7)//8 for n,_,_ in budget)==ref['side_bytes'] and ref['offset_bytes']==217*4,'index')
    need(ref['min_bits']<=sum(r[-1] for r in budget)<ref['min_bits']+216,'product bound')
    return dict(ratios=values,side_bytes=ref['side_bytes'],offset_bytes=ref['offset_bytes'],
                conventional=ref['side_bytes']+ref['offset_bytes'],lower_bits=ref['min_bits'],
                fields=sum(n for n,_,_ in budget),ones=sum(v for _,v,_ in budget),
                largest=max(n for n,_,_ in budget),passive=32768*216,margin=32768-max(n for n,_,_ in budget))


def checks(ref,receipt,compare=None):
    start=[ref['sites'][s]['source']['flat'] for s in SITES]
    need(receipt['raw']==start and set(receipt['modes'])==set(MODES),'inputs')
    ops={}
    results={}
    for tag in MODES:
        run=receipt['modes'][tag]
        b=run['storage']
        need(b['live']==42467328 and b['exponents']==6912 and b['packets']==12276,'bytes')
        need(b['external']==(ref['side_bytes'] if tag=='index' else 0) and
             b['offsets']==(ref['offset_bytes'] if tag=='index' else 0),'accounting')
        seen={}
        meta=set()
        for target,(j,r) in zip(TIMELINE,run['changes'],strict=True):
            need(target==j and len(bytes.fromhex(r))==128 and seen.setdefault(j,r)==r,'history')
            src=[ref['sites'][s] for s in SITES]
            tree=''.join((v['source'] if j<0 else v['states'][ORDER[j]][tag])['tree'] for v in src)
            need(tree==r[:192],'registered tree')
            if j>=0:meta.add(r[192:])
        need(len(meta)==1 and ((seen[-1][192:] in meta)==(tag=='masked')),'metadata')
        need(len(set(seen.values()))==9 and run['exit']==start,'restoration')
        if compare:need(run['changes']==compare['modes'][tag]['changes'],'host discrepancy')
        errors=[]
        proc=run['products']
        need(set(proc)=={s+'.'+k for s in SITES for k in ORDER},'state coverage')
        for k,records in proc.items():
            for n,(j,v,err) in zip(SIZE,records,strict=True):
                need(j==n and 0<=err<1e-5 and len(bytes.fromhex(v))==32,'FP64 comparison')
                need(ops.setdefault((k,j),v)==v,'unequal results')
                errors.append(err)
        results[tag]=dict(worst=max(errors),visits=100,product_count=len(errors),peels=10,
                          trajectory=sha(bytes.fromhex(''.join(v for _,v in run['changes']))),bytes=b)
    need(len(ops)==96,'paired calls')
    return dict(lanes=receipt['lanes'],threads=receipt['threads'],modes=results,equal_products=len(ops))


def summary(ns):
    need(ns and all(0<x<1e12 for x in ns),'timings')
    seq=sorted(ns)
    return dict(n=len(ns),median_ms=med(ns)/1e6,p99_ms=seq[math.ceil(.99*len(ns))-1]/1e6,
                max_ms=seq[-1]/1e6,under20=sum(i<20000000 for i in ns))


def phases(prof,observed,cache):
    need(prof['cache']==cache and prof['recheck_ns']>0 and prof['setup_ns']>=0,'verification regime')
    out={k:[] for k in ('end','pool','tree','coordinates_avg','coordinates_max','leaves_avg','leaves_max','peel_end',
                        'peel_coordinates_max','peel_leaves_max')}
    prev=0
    for (j,h),r in zip(observed['changes'][1:-1],prof['moves'],strict=True):
        need(r['target']==j and h==r['digest'] and len(r['workers'])==6,'second profile')
        s=ORDER[prev];t=ORDER[j]
        i=0
        while i<min(len(s),len(t)) and s[i]==t[i]:i+=1
        duration=r['elapsed']
        need(0<r['payload']+r['root']<=duration,'time bounds')
        need(all(n==36 and steps==len(t)+len(s)-2*i and x>0 and y>0 and x+y<=r['payload']
                    for x,y,n,steps in r['workers']),'worker accounting')
        out['end'].append(duration)
        out['pool'].append(r['payload'])
        out['tree'].append(r['root'])
        for a,label in enumerate(('coordinates','leaves')):
            workers=[v[a] for v in r['workers']]
            out[label+'_avg'].append(sum(workers)/6)
            out[label+'_max'].append(max(workers))
            if prev==7 and j==6:out['peel_'+label+'_max'].append(max(workers))
        if prev==7 and j==6:out['peel_end'].append(duration)
        prev=j
    return {k:med(v)/1e6 for k,v in out.items()}|dict(cache_ns=prof['setup_ns'],check_ns=prof['recheck_ns'])


def clocked(records,order,cpu):
    need([r['mode'] for r in records['runs']]==list(order),'order')
    need(records['input']==cpu['input'] and records['fault'] and records['team']==6 and records['lanes']==16,'setup')
    rows={}
    dot={}
    for rec in records['runs']:
        tag=rec['mode']
        observed=cpu['modes'][tag]
        intervals=rec['primary']
        need([[i,h] for i,n,h in intervals]==observed['changes'] and all(n>0 for i,n,h in intervals),'primary')
        need(rec['exit']==observed['exit'] and rec['storage']==observed['storage'],'bytes')
        ns=[n for i,n,h in intervals][1:-1]
        data=dict(changes=summary(ns),oldest=summary(ns[3::10]),entry=intervals[0][1]/1e6,
                  exit=intervals[-1][1]/1e6,admission=rec['registry_ns']/1e6,
                  profile=phases(rec['profile'],observed,False))
        if tag=='index':data['trusted']=phases(rec['cached'],observed,True)
        else:need(rec['cached'] is None,'trusted variant')
        need(set(rec['products'])==set(observed['products']),'product keys')
        means={}
        for key,raw in rec['products'].items():
            for (n,h,times),(count,stamp,_) in zip(raw,observed['products'][key],strict=True):
                need((n,h)==(count,stamp) and len(times)==3 and min(times)>0,'product receipt')
                means[key,n]=med(times)
        data['dot_ms']={n:med(t for (_,size),t in means.items() if size==n)/1e6 for n in SIZE}
        dot[tag]=means
        rows[tag]=data
    ratios={n:med(t/dot['index'][key] for key,t in dot['masked'].items() if key[1]==n) for n in SIZE}
    return dict(methods=rows,paired_ratio=ratios)


def result(folder=None):
    ref=read('expected.json')
    initial=read('arm.json')
    info=dict(proof=targets(ref),arm=checks(ref,initial))
    if folder:
        loc=Path(folder)
        cpu=read(loc/'verified.json')
        info['cpu']=checks(ref,cpu,initial)
        info['orders']=[clocked(read(loc/(tag+'.json')),order,cpu)
                        for tag,order in [('first',MODES),('second',MODES[::-1])]]
        info['strict']={k:all(t['methods'][k]['changes']['under20']==100 for t in info['orders']) for k in MODES}
    return info


if __name__=='__main__':print(json.dumps(result(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
