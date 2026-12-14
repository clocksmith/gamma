"""Exact arithmetic on the public scalar receipts. Never runs a model."""
from fractions import Fraction as Q
import hashlib,json
from pathlib import Path
from itertools import groupby

GROUPS=('solo-S2','binding-S2','solo-S4','binding-S4','binding-S1')
CORE=('qbase','integer','angles','lora')
ROOT=Path('../query/runs')
MANIFEST=Path('../duel/manifest.json')
def need(v):
    if not v:raise ValueError('invalid or incomplete results')

def number(z):
    need(type(z) in (int,float) and abs(z)<=60)
    return Q(z)

def data(g,split):
    labels=sorted([r for r in json.loads(MANIFEST.read_text()) if
                   r['group']==g and r['split']==split],key=lambda r:r['pair'])
    n={'fit':24,'val':16}[split]
    records=[]
    for j,rows in groupby(labels,key=lambda r:r['pair']):
        r=list(rows)
        pair={x['gold']:x['id'] for x in r}
        need(len(r)==2 and j==len(records) and set(pair)=={'YES','NO'})
        records.append((pair['YES'],pair['NO']))
    ids=[k for t in records for k in t]
    need(len(records)==n and len(set(ids))==2*n)
    path=ROOT/g/('results.jsonl' if split=='val' else 'fits.jsonl')
    arms=CORE+(('activation','restored') if split=='val' else ())
    index={a:{} for a in arms}
    for line in path.read_text().splitlines():
        r=json.loads(line)
        need(r['group']==g)
        if r['split']=='keep' and split=='val':continue
        a=r['arm'];k=r['id']
        need(k in ids and a in index and k not in index[a] and r['split']==split)
        index[a][k]=number(r['margin'])
    scores={a:[seq[k] for k in ids] for a,seq in index.items()}
    if split=='val':need(scores['qbase']==scores['restored'])
    return ids,scores,hashlib.sha256(path.read_bytes()).hexdigest()

def match(x,cut=Q(0)):
    u=x[::2];v=x[1::2]
    ordered=[k for k,(a,b) in enumerate(zip(u,v,strict=True)) if a>b]
    ties=[k for k,(a,b) in enumerate(zip(u,v,strict=True)) if a==b]
    complete=[k for k,(a,b) in enumerate(zip(u,v,strict=True)) if a>cut>=b]
    bits=[int(z>cut) for z in x]
    correct=[i for i,b in enumerate(bits) if b==(1-i%2)]
    return dict(items=len(correct),pairs=len(complete),ordered=len(ordered),ahead=ordered,
                complete=complete,correct=correct,yes=[j for j,b in enumerate(bits) if b],ties=ties)

def contrast(a,b,ids):
    def names(k):return [ids[i] for i in sorted(k)]
    aa,bb=set(a['correct']),set(b['correct'])
    za,zb=set(a['ahead']),set(b['ahead'])
    return dict(fixed=names(aa-bb),lost=names(bb-aa),gained=sorted(za-zb),reversed=sorted(zb-za))

def options(x):
    unique=sorted(set(x))
    yield unique[0]-1,Q(0)
    for l,r in zip(unique,unique[1:]):yield (l+r)/2,(r-l)/2
    yield unique[-1]+1,Q(0)

def train(x,use_pairs):
    def value(c):
        cut,space=c
        m=match(x,cut)
        return m['items'],m['pairs'] if use_pairs else 0,space,-abs(cut),-cut
    return max(options(x),key=value)[0]

def oracle(x,best):
    counts=set()
    changes=[]
    for t,_ in options(x):
        a=match(x,t)
        counts.add((a['items'],a['pairs']))
        changes.append(len(set(a['yes'])^set(best['yes'])))
    front=sorted((i,p) for i,p in counts if not any(k>=i and w>=p and (k,w)!=(i,p) for k,w in counts))
    return dict(frontier=front,fewest_disagreements=min(changes),
                same_counts=(best['items'],best['pairs']) in counts,
                dominates=any(i>=best['items'] and j>=best['pairs'] for i,j in counts),
                max_items=max(v[0] for v in counts),max_pairs=max(v[1] for v in counts))

def separate(base,changed,ids):
    common=[];distinct=[]
    for j in range(0,len(base),2):
        delta=sum(changed[j:j+2])-sum(base[j:j+2])
        common.extend([delta/2]*2)
    for orig,final,c in zip(base,changed,common,strict=True):
        distinct.append(final-orig-c)
    def energy(z):return sum(v**2 for v in z)
    den=sum((r-s)**2 for r,s in zip(base,changed,strict=True))
    need(energy(common)+energy(distinct)==den)
    need(all(v+u+s==r for r,v,u,s in zip(changed,base,common,distinct,strict=True)))
    points={'base':match(base),'common':match([a+b for a,b in zip(base,common,strict=True)]),
            'contrast':match([a+b for a,b in zip(base,distinct,strict=True)]),'actual':match(changed)}
    need(points['common']['ahead']==points['base']['ahead'] and
         points['contrast']['ahead']==points['actual']['ahead'])
    shares={}
    for metric in ('items','pairs'):
        b,m,c,a=[r[metric] for r in points.values()]
        shares[metric]=dict(common=(m-b+a-c)/2,contrast=(c-b+a-m)/2)
    return dict(fraction=float(energy(common)/den) if den else None,points=points,
                residual=contrast(points['actual'],points['common'],ids),credit=shares)

def evaluate(g):
    fitids,fit,first=data(g,'fit')
    ids,dev,second=data(g,'val')
    need(not set(fitids)&set(ids))
    raw={a:match(v) for a,v in dev.items()}
    trained={}
    for a,x in fit.items():
        trained[a]={}
        for name,pairs in (('scalar',False),('paired',True)):
            cut=train(x,pairs)
            trained[a][name]=dict(cut=str(cut),fit=match(x,cut),val=match(dev[a],cut))
    t=sum(fit['qbase'])/len(fitids)-sum(fit['integer'])/len(fitids)
    best=raw['integer']
    ceil=oracle(dev['qbase'],best)
    passed=(best['ordered']>raw['qbase']['ordered'] and best['items']>ceil['max_items']
            and best['pairs']>ceil['max_pairs'])
    return dict(fit_sha=first,val_sha=second,ids=ids,fitids=fitids,raw=raw,
                original_fit={a:match(v) for a,v in fit.items()},
                compared={a:contrast(best,r,ids) for a,r in raw.items() if a!='integer'},
                fitted=trained,mean=dict(cut=str(t),fit=match(fit['qbase'],t),val=match(dev['qbase'],t)),
                oracle=ceil,passes=passed,
                effects={a:separate(dev['qbase'],dev[a],ids) for a in CORE[1:]})

if __name__=='__main__':
    print(json.dumps({g:evaluate(g) for g in GROUPS},indent=1,sort_keys=True,allow_nan=False))
