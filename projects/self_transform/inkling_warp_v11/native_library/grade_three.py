"""Audit actual three-release transitions, exact universal counts and alternative capacities."""
from collections import Counter
from pathlib import Path
from statistics import median
import json,math,sys

def require(ok,msg):
    if not ok:raise ValueError(msg)
def unique(v):
    require(len(dict(v))==len(v),'duplicate field')
    return dict(v)
def read(x):return json.loads(Path(x).read_bytes(),object_pairs_hook=unique)
def valid(h):return len(h)==64 and all(a in '0123456789abcdef' for a in h)
def clock(z):return z>=0 and math.isfinite(z)

def evaluate(path):
    info=read(path/'input.json')
    end=read(path/'end.json')
    prior=read('../native_gauge/measured/projections.json')
    public=read('../peft_check/results.json')['rows']
    pins=read('../peft_check/pins.json')
    catalog=read('color.json')
    for q,n in zip(catalog,(6,12),strict=True):
        p=q['labels'][-1]
        require(p['full_sums']==0 and p['full']==n and p['minimum_choices']==3,'coloring')
    volume=info['volume']
    require(volume==622854144==sum(math.prod(q['dimensions']) for q in prior),'size')
    require(end['elapsed_s']<=14400 and end['rss']<5*2**30 and end['rss']>=info['rss'],'allowance')
    require([v['initial'] for v in prior]==info['base']==end['base'] and len(prior)==120,'base')
    require(valid(info['sha']) and end['library_sha']==info['sha'],'library')
    raw=size=0
    methods=Counter()
    hashes=[]
    for j,q in zip([0,1,5],info['source'],strict=True):
        r=public[j]
        require(q['index']==j+1 and r['commit']==q['revision'] and r['repo']==q['repo']
            and q['digest']==pins[j]['files']['adapter_model.safetensors']['sha256']
            and q['source_bytes']==r['payload_bytes'] and valid(q['factor_hash']),'release')
        require([a['name'] for a in q['stats']]==['raw','DEFLATE','DEFLATE_planes','XZ','XZ_planes'],'codec list')
        lengths=[a['size'] for a in q['stats']]
        require(q['source_bytes']==lengths[0] and 0<min(lengths)==q['bytes'] and
            q['code']==lengths.index(min(lengths)),'shortest')
        for a in q['stats']:methods[a['name']]+=a['size']
        hashes.append(q['factor_hash'])
        raw+=q['source_bytes']
        size+=q['bytes']
    require(size+3*46==info['bytes'] and raw==68616192,'compression')
    optimistic=volume//2
    modes=[3,2]+([1] if 8*info['bytes']<=optimistic else [])
    require(modes==info['modes'],'control opportunity')
    itinerary=[1,3,7,6,4,0,6,2,5,0]
    results={}
    targets={}
    rawdata={}
    for mode in modes:
        before=info['base']
        states={0:before}
        total_s=0
        records=[]
        for j,num in enumerate(itinerary):
            fail=path/f'{mode}-{j}-rejection.json'
            if fail.exists():
                f=read(fail)
                require(mode==1 and j==0 and f['unchanged'] and f['issue']=='capacity','retired setup')
                break
            u=read(path/f'{mode}-{j}.json')
            require(u['mode']==mode and u['new']==num and u['old']==(0 if j==0 else itinerary[j-1]),'order')
            require(hashes==u['adapter'] and u['bytes']==info['bytes'] and u['compressed']==info['sha'],'payload')
            require(u['from_sha']==before and u['rss']<=end['rss'],'state chain')
            timing=[u[s+'_s'] for s in ['pin','extract','preflight','write','check']]
            require(all(map(clock,timing)) and math.isclose(sum(timing),u['seconds'],abs_tol=1e-6),'timing')
            before=u['to_sha']
            require(len(before)==120 and states.setdefault(num,before)==before,'out of order removal')
            ref=[x['ordinary'] for x in u['proof']]
            require(targets.setdefault(num,ref)==ref and
               (num or ref==before==info['base']) and (num!=4 or ref==[q['ordinary'] for q in prior]),'reference')
            metrics=Counter()
            metrics['spare']=10**9
            counts=Counter()
            for i,(k,q,b) in enumerate(zip(u['proof'],prior,before,strict=True)):
                require(k['site']==i and k['shape']==q['dimensions'] and k['active']==b and
                         valid(b) and valid(k['ordinary']),'site')
                a=k['metrics']
                if not num:
                    require(not a and not k['external'],'unload')
                    continue
                n=math.prod(k['shape'])
                strips=k['shape'][0]//64
                require(a['raw_words']==n and a['strips']==strips and 0<=a['used']<=a['pairs']<=n//2,'slots')
                require(0<=a['two']<=a['used'] and 2*a['two']<=a['moves']<=a['used']+a['two'] and
                  (not a['two'] or mode==2) and a['peak']<=1,'movement')
                require(0<=a['aliases']<=8*a['rank_bytes']<=a['aliases']+7*strips and a['spare']>=0,'rank')
                require(a['body']+a['rank_bytes']+strips*a['spare']<=a['capacity'],'capacity')
                require(a['body']>0 and a['rank_bytes']>=0 and a['error']>=a['ordinary_error']>=0 and
                        min(a['change'],a['displacement'],a['max_delta'],a['peak_error'])>=0,'error')
                header=strips*133
                full=header+a['body']+a['rank_bytes']
                if mode==3:
                    require(a['used']%96==0 and full<=a['used']//96*19<=full+18*strips and
                            (a['capacity']+header)*96%19==0 and
                            0<=a['pairs']-(a['capacity']+header)*96//19<=95*strips,'trit quantization')
                else:
                    require(a['used']*mode==8*full and
                       0<=a['pairs']*mode-8*(header+a['capacity'])<=7*strips,'scalar packing')
                require(all(m>=2 and count>0 for m,count in k['external']) and
                        (mode==3 or not k['external']),'ordinary alias counts')
                counts.update(dict(k['external']))
                for field,val in a.items():
                    require(clock(val),'nonfinite cost')
                    if field in ('max_delta','peak','peak_error'):metrics[field]=max(metrics[field],val)
                    elif field=='spare':metrics[field]=min(metrics[field],val)
                    else:metrics[field]+=val
            rec=dict(old=u['old'],new=num,seconds=u['seconds'],extract=timing[1],check=timing[2],
                write=timing[3],rss=u['rss'])
            total_s+=u['seconds']
            if num:
                require(metrics['body']==info['bytes'] and metrics['raw_words']==volume and
                        metrics['strips']==3936,'complete')
                require(rawdata.setdefault(num,(metrics['aliases'],metrics['rank_bytes'],metrics['pairs']))==
                        (metrics['aliases'],metrics['rank_bytes'],metrics['pairs']),'unequal evidence')
                require(metrics['ordinary_error']>0 and metrics['change']>0,'signal')
                rec.update(metrics=dict(metrics),ratio=math.sqrt(metrics['error']/metrics['ordinary_error']),
                         energy=math.sqrt(metrics['error']/metrics['change']),
                         adjusted=math.sqrt(metrics['displacement']/volume))
                if mode==3:
                    cardinality=math.prod(m**n for m,n in counts.items())
                    rec.update(ordinary_bits=(cardinality-1).bit_length(),
                            ordinary_bytes=((cardinality-1).bit_length()+7)//8)
            records.append(rec)
        if not records:
            results[mode]=dict(rejected=True)
            continue
        require(len(records)==10 and len(states)==8 and before==info['base'],'state coverage')
        elapsed=[d['seconds'] for d in records]
        results[mode]=dict(rejected=False,moves=records,seconds=total_s,median=median(elapsed),
                    p90=sorted(elapsed)[8],maximum=max(elapsed))
    seconds=sum(a.get('seconds',0) for a in results.values())+info['fetch_s']+info['prepare_s']
    require(end['elapsed_s']>=seconds,'elapsed cost')
    a=results[3]['moves']
    b=results[2]['moves']
    distinct=[0,1,2,3,4,7,8]
    require([a[j]['new'] for j in distinct]==[1,3,7,6,4,2,5],'unique masks')
    proof=dict(coverage=True,exact=True,
        additive_size=8*size>optimistic,all_scalar_two=all(b[j]['metrics']['two']>0 for j in distinct),
        lower_error=[a[j]['new'] for j in distinct if a[j]['energy']<b[j]['energy']])
    return dict(reports=results,raw=raw,code=size,compressed=info['bytes'],alternative=dict(methods),
        projection_bytes=volume*2,optimistic_binary=optimistic//8,tests=proof,
        runtime_s=end['elapsed_s'],peak=end['rss'])

if __name__=='__main__':print(json.dumps(evaluate(Path(sys.argv[1])),indent=2,sort_keys=True,allow_nan=False))
