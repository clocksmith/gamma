"""Separate integer recount. No imports from the authoring scorer or model."""
from pathlib import Path
from fractions import Fraction
from hashlib import sha256
import json

def ok(v):
    if not v:raise ArithmeticError('invalid attribution')

def recount(x,t,labels,ids):
    order=[];complete=[];rights=[];yes=[];ties=[]
    obs={}
    for i,name in enumerate(ids):
        q=labels[name]
        gold=q['gold']=='YES'
        p=q['pair']
        v=x[i]
        if v>t:yes.append(i)
        if (v>t)==gold:rights.append(i)
        obs.setdefault(p,{})[gold]=v
    for k,d in sorted(obs.items()):
        if d[True]>d[False]:order.append(k)
        if d[True]==d[False]:ties.append(k)
        if d[True]>t and d[False]<=t:complete.append(k)
    return dict(items=len(rights),pairs=len(complete),ordered=len(order),ahead=order,complete=complete,
                correct=rights,yes=yes,ties=ties)

def choices(v,labels,ids,scale):
    # Sort the scores and move the threshold past one distinct value at a time.
    xs=sorted(set(v))
    cuts=[(xs[0]-scale,0)]
    for j,y in enumerate(xs[:-1]):
        ok((xs[j+1]+y)%2==0)
        cuts.append(((xs[j+1]+y)//2,xs[j+1]-y))
    cuts.append((xs[-1]+scale,0))
    return [(r,w,recount(v,r,labels,ids)) for r,w in cuts]

def diff(x,y,ids):
    def distinct(k,a,b):return [z for z in a[k] if z not in b[k]]
    return dict(fixed=[ids[k] for k in distinct('correct',x,y)],lost=[ids[k] for k in distinct('correct',y,x)],
                gained=distinct('ahead',x,y),reversed=distinct('ahead',y,x))

def verify(g,entry):
    rows=json.loads(Path('../duel/manifest.json').read_text())
    labels={r['id']:r for r in rows if r['group']==g}
    source={}
    for kind,file in [('fit','fits'),('val','results')]:
        p=Path('../query/runs',g,file+'.jsonl')
        ok(entry[kind+'_sha']==sha256(p.read_bytes()).hexdigest())
        ids=entry['fitids' if kind=='fit' else 'ids']
        group=sorted([k for k,r in labels.items() if r['split']==kind],
                     key=lambda k:(labels[k]['pair'],labels[k]['gold']!='YES'))
        ok(ids==group)
        for r in map(json.loads,p.read_text().splitlines()):
            if r['split']!=kind:continue
            source.setdefault((kind,r['arm']),{})[r['id']]=Fraction(r['margin'])
    scale=2*max(y.denominator for x in source.values() for y in x.values())
    vector={}
    for (kind,a),d in source.items():
        ids=entry['fitids' if kind=='fit' else 'ids']
        v=[int(d[k]*scale) for k in ids]
        vector[kind,a]=v
        m=recount(v,0,labels,ids)
        if kind=='fit':
            ok(m==entry['original_fit'][a])
            opts=choices(v,labels,ids,scale)
            for mode in ('scalar','paired'):
                r=entry['fitted'][a][mode]
                opts.sort(key=lambda t:(-t[2]['items'],-t[2]['pairs'] if mode=='paired' else 0,-t[1],abs(t[0]),t[0]))
                ok(r['fit']==opts[0][2] and Fraction(r['cut'])*scale==opts[0][0])
        else:ok(m==entry['raw'][a])
    ids=entry['ids']
    for a in entry['fitted']:
        for v in entry['fitted'][a].values():
            ok(v['val']==recount(vector['val',a],Fraction(v['cut'])*scale,labels,ids))
    t=Fraction(sum(vector['fit','qbase'])-sum(vector['fit','integer']),len(entry['fitids']))
    ok(Fraction(entry['mean']['cut'])*scale==t)
    for k in ('fit','val'):
        ok(entry['mean'][k]==recount(vector[k,'qbase'],t,labels,ids if k=='val' else entry['fitids']))
    best=entry['raw']['integer']
    for a,x in entry['compared'].items():ok(x==diff(best,entry['raw'][a],ids))
    orig=vector['val','qbase']
    ranks=choices(orig,labels,ids,scale)
    support=sorted(set((r['items'],r['pairs']) for _,_,r in ranks),reverse=True)
    pts=[];height=-1
    for i,j in support:
        if j>height:
            pts.insert(0,[i,j])
            height=j
    c=entry['oracle']
    ok(c['frontier']==pts and c['max_items']==support[0][0] and c['max_pairs']==height)
    ok(c['same_counts']==((best['items'],best['pairs']) in support))
    ok(c['dominates']==any(i>=best['items'] and j>=best['pairs'] for i,j in support))
    ok(c['fewest_disagreements']==min(len(set(best['yes'])^set(m['yes'])) for _,_,m in ranks))
    ok(entry['passes']==(best['ordered']>entry['raw']['qbase']['ordered'] and best['items']>support[0][0] and best['pairs']>height))
    for a,d in entry['effects'].items():
        v=vector['val',a]
        # The matched partner is the adjacent id of opposite parity.
        mov=[z-u for z,u in zip(v,orig)]
        midpoint=[(mov[j]+mov[j^1])//2 for j in range(len(ids))]
        n=sum(q*q for q in mov)
        ok(d['fraction']==(sum(x*x for x in midpoint)/n if n else None))
        common=[m+z for m,z in zip(midpoint,orig)]
        contrast=[s-m for s,m in zip(v,midpoint)]
        ok(all(c+x==b+y for c,x,b,y in zip(common,contrast,orig,v)))
        p=d['points']
        ok(p['common']==recount(common,0,labels,ids) and p['contrast']==recount(contrast,0,labels,ids))
        ok(p['actual']==entry['raw'][a] and p['base']==entry['raw']['qbase'])
        ok(d['residual']==diff(p['actual'],p['common'],ids))
        for metric in ('items','pairs'):
            r=d['credit'][metric]
            ok(sum(r.values())==p['actual'][metric]-p['base'][metric])
            ok(r['contrast']-r['common']==p['contrast'][metric]-p['common'][metric])

if __name__=='__main__':
    archive=json.loads(Path('receipt.json').read_text())
    ok(sorted(archive)==['binding-S1','binding-S2','binding-S4','solo-S2','solo-S4'])
    for g,t in archive.items():verify(g,t)
    print('Recounted training cutoffs, orderings, mixed scores and joint frontiers for all five groups.')
