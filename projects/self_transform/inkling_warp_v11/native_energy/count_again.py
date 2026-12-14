"""Independent sparse count by dropping the least expensive groups first. Standard library."""
from collections import Counter
from functools import lru_cache
from statistics import median
from pathlib import Path
import math,gzip,hashlib,json,sys

ARMS=('external','straight','pairs','phase','single','exchange','disjoint','bit')
SOURCES=('trained','public','query')
def read(path):return json.loads(Path(path).read_bytes())
def check(b,s):
    if not b:raise ValueError(s)

def threshold(profile,value,matched):
    """One unit here is a pair at the binary16 minimum spacing."""
    levels={}
    for e,a,b,m in profile:
        check(0<=e<30 and 1<=a<=b and m>0,'bin')
        levels.setdefault(e,[]).append((a,b,m))
    def shape(g):return sum(a*n for a,b,n in g)
    if value is None:
        count=math.prod((2**shape(g) if matched else
             math.prod(math.comb(a+b,a)**m for a,b,m in g)) for g in levels.values())
        return count,count
    check(value>=0 and not value%2,'units')
    if not levels:return 1,int(value>0)
    begin=min(levels)
    end=max(levels)
    v=value//2
    polynomials={}
    for e,group in levels.items():
        cap=min(shape(group),v//(4**e))
        if matched:
            n=shape(group)
            polynomials[e]=[math.comb(n,j) for j in range(cap+1)]
        else:
            # Number at j exchanges is <= (3072^2)^j including both positions.
            width=24*cap+1
            mask=2**width-1
            mod=2**(width*(cap+1))
            p=1
            for a,b,m in group:
                binomial=sum(math.comb(a,j)*math.comb(b,j)<<(width*j) for j in range(min(cap,a)+1))
                p=(p*pow(binomial,m,mod))%mod
            polynomials[e]=[(p>>(width*j))&mask for j in range(cap+1)]
    @lru_cache(None)
    def count(e,budget):
        if budget<0:return 0
        if budget==0 or e>end:return 1
        return sum(n*count(e+1,(budget-j)//4) for j,n in enumerate(polynomials.get(e,[1])) if j<=budget)
    hi=count(begin,v//(4**begin))
    lo=count(begin,(v-1)//(4**begin))
    count.cache_clear()
    return hi,lo

def verify_profile(row):
    K=row['K']
    check(math.prod(row['origins'])==K>1 and min(row['origins'])>=2,'radices')
    for desc,matched,limit in [('permitted',False,'exchange'),('permitted',True,'disjoint'),
                             ('all',False,'lower'),('all',True,'fixed_lower')]:
        cost=row[limit]
        hi,lo=threshold(row[desc],cost,matched)
        check(hi<K if cost is None else lo<K<=hi,limit)
    a,b,c,d=[row[k] if row[k] is not None else math.inf for k in ('exchange','disjoint','lower','fixed_lower')]
    check(c<=a<=b and c<=d<=b,'inclusions')
    return dict(rows=1,sharp=int(c==a and a<math.inf),strict=int(a<d),failed=int(a==math.inf),
                fixed_failed=int(b==math.inf),unmatched=int(c==math.inf),worst=0 if a==math.inf else a,
                optimal_fixed=0 if b==math.inf else b)

def names():
    for i in (17,23):
        for t in ('S2','S4'):
            for fit in ('plain_lora','svd_lora'):
                yield 'trained',f'o{i}-solo-{t}-{fit}'
        for j in range(1,10):
            yield 'public',f'o{i}-public-{j:02d}'
            if j!=1:yield 'query',f'q{i}-public-{j:02d}'

def sha(v):
    check(len(v)==64 and len(bytes.fromhex(v))==32,'digest')
    return v

def grade(root):
    sites={}
    data={x:[] for x in SOURCES}
    start={}
    pins=read('../peft_check/pins.json')
    check(set(p.stem for p in root.glob('*.json'))=={'environment'}|{k for _,k in names()},'roster')
    for group,tag in names():
        z=read(root/(tag+'.json'))
        check(z['cohort']==group and z['shape']==([3072,2304] if group=='query' else [2304,3072]),'site')
        addr=(z['site'],z['kind'])
        check(z['kind']+str(z['site'])+'-'+z['tag']==tag and tuple(z['arms'].keys())==tuple(sorted(ARMS)),'name or roster')
        base=(sha(z['raw']),sha(z['initial']))
        check(start.setdefault(addr,base)==base,'common base')
        if group!='trained':
            pin=pins[int(tag[-2:])-1]
            check(z['revision']==pin['commit'] and z['repo']==pin['name'],'identity')
            if group=='query':check(z['file']==pin['files']['adapter_model.safetensors']['sha256'],'public hash')
        if group!='query':
            ref=read(Path('../native_phase/measured')/(tag[1:]+'.json'))
            check((z['initial'],z['source'])==(ref['initial'],ref['source']),'earlier source')
            for k in ARMS[:5]:
                check(z['arms'][k]['sha']==ref['arms'][k]['sha'],'control SHA')
                check(math.isclose(z['arms'][k]['cost']*2.**-48,ref['arms'][k]['disturbance'],rel_tol=1e-13),'reference error')
        proof=gzip.decompress((root/(tag+'.jsonl.gz')).read_bytes())
        check(hashlib.sha256(proof).hexdigest()==z['proof_sha'],'counts seal')
        rows=Counter()
        last=-1
        packed=0
        for r in map(json.loads,proof.splitlines()):
            check(last<r['row']<z['shape'][0],'row')
            last=r['row']
            for bins in ('permitted','all'):
                check(sum((a+b)*m for e,a,b,m in r[bins])<=z['shape'][1],'bad groups')
            packed+=(r['K']-1).bit_length()
            rows.update(verify_profile(r))
        check(rows['rows']==z['ambiguous'] and (packed+7)//8==z['packed'],'transport size')
        check(sha(z['source']) and z['reference_energy']>0,'adapter')
        for k,a in z['arms'].items():
            if 'rejected' in a:continue
            check(a['undo']['sha']==z['initial'] and a['install']['sha']==sha(a['sha']),'round trip')
            check(0<=a['rows']<=a['cells']<=a['cost'] and 0<=a['peak']<=a['cost'],'perturbation')
            check(a['error']>=0 and math.isfinite(a['error']),'error')
            if k not in ('single','bit'):check(a['different']==0,'histogram')
            for op in ('install','undo'):
                b=a[op]
                check(b['side_bytes']==(z['packed'] if k=='external' else 0),'state')
                check(math.isclose(b['elapsed_s'],sum(b[i+'_s'] for i in ('pin','preflight','commit','verify')),abs_tol=1e-6),'cost')
        check(z['arms']['external']['cost']==0,'reference')
        sites[tag]=dict(rows)
        data[group].append(z)
    results={}
    for name,cohort in data.items():
        info=Counter()
        for group,tag in names():
            if group==name:info.update(sites[tag])
        count=len(cohort)
        total=sum(z['reference_energy'] for z in cohort)
        costs={}
        for k in ARMS:
            a=[z['arms'][k] for z in cohort if 'rejected' not in z['arms'][k]]
            row=dict(exact=len(a))
            if len(a)==count:
                row.update(cells=sum(v['cells'] for v in a),square=sum(v['cost'] for v in a),
                    peak=max(v['peak'] for v in a),error=math.sqrt(sum(v['error'] for v in a)/total),
                    install=1000*median(v['install']['elapsed_s'] for v in a),
                    undo=1000*median(v['undo']['elapsed_s'] for v in a))
            costs[k]=row
        deploy=costs['exchange']['exact']==count and not info['failed'] and all(
              z['arms']['exchange']['error']<=1.0201*z['arms']['external']['error'] for z in cohort)
        pairs={}
        for k in ARMS:
            score=Counter(wins=0,ties=0,losses=0)
            for z in cohort:
                x,y=z['arms']['exchange'],z['arms'][k]
                if 'rejected' in x or 'rejected' in y:continue
                score['wins' if x['cost']<y['cost'] else 'ties' if x['cost']==y['cost'] else 'losses']+=1
            pairs[k]=dict(score)
        def beats(k,n,d):
            return (costs[k]['exact']==count==costs['exchange']['exact'] and
                    costs['exchange']['square']*d<=costs[k]['square']*n and costs[k]['square']>0)
        tests=dict(returned=bool(deploy),objective=beats('phase',1,2) and beats('straight',9,10),
                   flexibility=beats('disjoint',9,10),
                   sharp=info['rows']>0 and info['sharp']*100>=99*info['rows'])
        results[name]=dict(sites=count,reference=total,classes=dict(info),methods=costs,comparisons=pairs,
            bytes=sum(z['packed'] for z in cohort),tests=tests)
    flags={k:all(v['tests'][k] for v in results.values()) for k in tests}
    return dict(groups=results,sites=sites,tests=flags)
if __name__=='__main__':print(json.dumps(grade(Path(sys.argv[1])),indent=2,sort_keys=True,allow_nan=False))
