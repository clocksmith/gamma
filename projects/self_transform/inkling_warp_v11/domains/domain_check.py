"""Rescore *frozen* predictions at two granularities. No external libraries or model calls."""
from fractions import Fraction as F
from pathlib import Path
import hashlib,itertools,json,math,sys

ANCHORS=('BF01','FQ01')
PRIMARY=('adam4','adam8','warm4','warm8','rr4','rr8','half4','byte8')
ADAPTERS=PRIMARY+('rr16','rr64','warm16','warm64','adam16','adam64','four15')
EXTERNAL=('ridge','binary','E8','nearest','tfidf')
SOURCE="b947b579d3b8e74b06f93b01083d8efaff2888b43a3e362533bd88a6e1211b3a"

def require(ok,why):
    if not ok:raise ValueError(why)
def decode(row):
    def collect(pairs):
        d=dict(pairs)
        require(len(d)==len(pairs),'duplicate key')
        return d
    return json.loads(row,object_pairs_hook=collect)
def read(p):
    return decode(Path(p).read_bytes())

def domain_map(doc):
    require(doc['sha256']==SOURCE,'incorrect upstream domain version')
    d=doc['ids']
    require(len(d)==10 and all(d.values()),'missing domain')
    require(sorted(i for ids in d.values() for i in ids)==list(range(64)),'assignment')
    # Use the original domain membership even if a modified partition covers all intents.
    require(doc==read('mapping.json'),'different membership')
    return d

def derive(raw,names):
    require(hashlib.sha256(raw).hexdigest()==SOURCE,'upstream')
    m=decode(raw)
    require(len(names)==len(set(names))==64 and len(m)==10 and
            len(set(sum(m.values(),[])))==sum(map(len,m.values()))==150,'labels')
    return dict(sha256=SOURCE,ids={a:[i for i,j in enumerate(names) if j in v] for a,v in sorted(m.items())})

def score(rows,panel,verdict):
    ids=[j for j,k,_ in panel['assess']]
    labels=[k for j,k,_ in panel['assess']]
    require(len(ids)==len(set(ids))==1024 and all(labels.count(j)==16 for j in range(64)),'panel')
    require(tuple(verdict['primaries'])==ANCHORS and
            tuple(verdict['controls'])==PRIMARY and verdict['holm_family_size']==16,'hypotheses')
    flags={}
    for row in rows:
        method=row['arm']
        require(method not in flags and method in verdict['arms'],'roster')
        require(row['indices']==ids,'row order')
        values=row['predicted']
        require(len(values)==len(ids) and all(type(k)==int and 0<=k<64 for k in values),'predicted code')
        bits=[int(a==b) for a,b in zip(labels,values,strict=True)]
        counts=[0]*64
        for b,c in zip(bits,labels,strict=True):counts[c]+=b
        ref=verdict['arms'][method]
        require(ref['correct']==sum(bits) and ref['per_class_correct']==counts,'source counts')
        flags[method]=bits
    require(len(flags)==27 and set(flags)==set(verdict['arms']),'method missing')
    return flags,labels

def holm(values):
    m=len(values)
    high=F(0)
    results={}
    for i,(k,v) in enumerate(sorted(values.items(),key=lambda t:t[1])):
        high=min(F(1),max(high,(m-i)*v))
        results[k]=high
    return results

def votes(outcomes,exhaust=False):
    win=sum(v>0 for v in outcomes)
    lose=sum(v<0 for v in outcomes)
    m=win+lose
    p=F(sum(math.comb(m,j) for j in range(win,m+1)),1<<m)
    if exhaust:
        # Every subset of non-ties wins, all others lose.
        allocations=itertools.product((-1,1),repeat=m)
        exact=F(sum(sum(s)>=win-lose for s in allocations),2**m)
        require(p==exact,'domain enumeration')
    return (win,len(outcomes)-m,lose),p

def analyze(flags,labels,domains,ref):
    by={k:[i for i,j in enumerate(labels) if j in xs] for k,xs in domains.items()}
    require(sorted(sum(by.values(),[]))==list(range(1024)),'domain assignment')
    count={k:{a:sum(bits[i] for i in ids)for a,bits in flags.items()}for k,ids in by.items()}
    result=dict(domain_counts=count,n={k:len(v)for k,v in by.items()})
    tests={}
    coarser={}
    comparisons={}
    for a in ANCHORS:
        comparisons[a]={}
        for b in sorted(set(flags)-{a}):
            refpair=ref['comparisons'][a][b]
            gains={k:row[a]-row[b] for k,row in count.items()}
            x=[u-v for u,v in zip(flags[a],flags[b],strict=True)]
            delta=sum(x)
            require(delta==sum(gains.values()) and delta*100/1024==refpair['accuracy_difference_pp'],'gain')
            class_delta=[sum(s for s,l in zip(x,labels) if l==k) for k in range(64)]
            case_wins=[sum(s>0 and l==k for s,l in zip(x,labels)) for k in range(64)]
            case_losses=[sum(s<0 and l==k for s,l in zip(x,labels)) for k in range(64)]
            require(sum(case_wins)==refpair['corrected'] and sum(case_losses)==refpair['broken'],'movements')
            v,p=votes(class_delta)
            require(v==tuple(refpair['classes_'+f]for f in ('won','tied','lost')) and
                    p==F(refpair['one_sided_sign_p_exact']),'class sign test')
            w,q=votes(list(gains.values()),True)
            if b in PRIMARY:
                tests[a,b]=p
                coarser[a,b]=q
            rates={k:F(gains[k],len(v))for k,v in by.items()}
            rest={k:F(delta-gains[k],1024-len(v))for k,v in by.items()}
            comparisons[a][b]=dict(item_mean=F(delta,1024),equal_mean=sum(rates.values())/10,
                  votes=w,unadjusted=q,pairs=case_wins,breaks=case_losses,by_domain=rates,
                  omitted=rest,lowest=min(rates.values()),highest=max(rates.values()),
                  worst_drop=min(rest.values()),best_drop=max(rest.values()))
    result['comparisons']=comparisons
    result['coarse_gate']={}
    require(len(coarser)==16,'family')
    nominal=holm(tests)
    adjusted=holm(coarser)
    for a,b in tests:
        r=ref['comparisons'][a][b]
        require(r['in_holm_family'] and F(r['holm_adjusted_p_exact'])==nominal[a,b],'intent correction')
        z=comparisons[a][b]
        z['adjusted']=adjusted[a,b]
        z['passed']=min(z['item_mean'],z['equal_mean'])>=F(1,20) and z['adjusted']<=F(1,40)
    result['coarse_gate']={a:all(comparisons[a][b]['passed']for b in PRIMARY)for a in ANCHORS}
    result['oracle']={}
    for name,group in [('eight',PRIMARY),('low_rank',ADAPTERS),('external',EXTERNAL)]:
        winners={k:[i for i in group if row[i]==max(row[t]for t in group)]for k,row in count.items()}
        result['oracle'][name]=dict(winners=winners,correct=sum(count[k][idx[0]]for k,idx in winners.items()))
    return result

def run():
    panel=read('../bithead/panel.json')
    ref=read('../route/verdict.json')
    rows=[decode(row)for folder in ('bithead','route')
          for row in Path('..',folder,'runs','predictions.jsonl').read_bytes().splitlines()]
    flags,labels=score(rows,panel,ref)
    return analyze(flags,labels,domain_map(read('mapping.json')),ref)

if __name__=='__main__':
    if sys.argv[1:]:
        print(json.dumps(derive(Path(sys.argv[1]).read_bytes(),read('../bithead/panel.json')['intents']),indent=2))
    else:print(json.dumps(run(),default=str,indent=1))
