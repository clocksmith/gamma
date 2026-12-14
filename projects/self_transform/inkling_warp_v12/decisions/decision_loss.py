"""Conditional losses using only the fitting examples and their causal answer prefixes."""
from collections import Counter,defaultdict
import itertools,math
import torch as t
import torch.nn.functional as F
from read_cases import need


class Branches:
    def __init__(self,rows):
        self.ids={r['case']:tuple(r['goal']) for r in rows}
        self.nodes=defaultdict(Counter)
        for seq in self.ids.values():
            for i,a in enumerate(seq):
                self.nodes[seq[:i]][a]+=1
        self.split={prefix:tuple(sorted(names)) for prefix,names in self.nodes.items() if len(names)>1}
        self.candidates=sorted({a for q in self.split.values() for a in q})
        self.lookup={tok:i for i,tok in enumerate(self.candidates)}
        self.paths={name:[i for i in range(len(seq)) if seq[:i] in self.split] for name,seq in self.ids.items()}
        need(all(self.paths.values()) and all(seq not in self.nodes for seq in self.ids.values()),'distinct terminal classes')
        self.names=tuple(self.ids)

    def null(self):
        count=len(self.ids)
        opportunities=sum(map(len,self.ids.values()))
        classes=Counter(self.ids.values())
        expected=-sum(x*math.log(x/count) for x in classes.values())
        nodes=[]
        for prefix,v in self.nodes.items():
            if len(v)<2:continue
            m=sum(v.values())
            nodes.append(dict(position=len(prefix),counts=sorted(v.values()),errors=m-max(v.values()),
                              nll=-sum(a*math.log(a/m) for a in v.values())))
        need(math.isclose(expected,sum(n['nll'] for n in nodes),abs_tol=1e-12),'entropy')
        path=()
        while path in self.nodes:
            v=self.nodes[path]
            path+=min(v,key=lambda a:(-v[a],a)),
        return dict(examples=count,tokens=opportunities,classes=len(classes),nodes=nodes,total_nll=expected,
                    hits=opportunities-sum(x['errors'] for x in nodes),nll=expected/opportunities,
                    greedy=classes[path],best=max(classes.values()),split=sum(map(len,self.paths.values())))

    def pack(self,batch):
        plan=[]
        offsets=[]
        pos=0
        for row in batch:
            name=row['case']
            seq=self.ids[name]
            need(seq==tuple(row['goal']),'answer changed')
            offsets.append(len(plan))
            for j in self.paths[name]:
                plan.append((pos+j,seq[:j],seq[j]))
            pos+=len(seq)
        offsets.append(len(plan))
        return plan,offsets

    def costs(self,scores,plan,offsets):
        """Only the capped logits of observed children, at the visited nodes."""
        need(scores.shape==(len(plan),len(self.lookup)) and len(offsets)==3,'two decisions')
        ll=[]
        for z,(_,node,label) in zip(scores,plan,strict=True):
            ix=[self.lookup[k] for k in self.split[node]]
            ll.append(t.logsumexp(z[ix],0)-z[self.lookup[label]])
        d=t.stack([t.stack(ll[lo:hi]).mean() for lo,hi in zip(offsets,offsets[1:])]).mean()
        r=d
        for j in range(min(offsets[1],offsets[2]-offsets[1])):
            _,left,a=plan[j]
            _,right,b=plan[offsets[1]+j]
            need(left==right,'common answer prefix')
            if a==b:continue
            ix,iy=self.lookup[a],self.lookup[b]
            diff=scores[j]-scores[offsets[1]+j]
            r=F.softplus(diff[iy]-diff[ix])
            break
        return d,r

    def aux(self,h,head,batch):
        plan,bounds=self.pack(batch)
        chosen=[p[0] for p in plan]
        z=h[chosen]@head.to(h.dtype).T
        return self.costs(30*(z/30).tanh(),plan,bounds)

    def criterion(self,m,batch,ordinary,labels,detail):
        table=m.d['lm_head.weight'][self.candidates].float()
        def evaluate(h):
            normal,n=ordinary(h,labels)
            conditional,relative=self.aux(h,table,batch)
            detail.update(ordinary=float(normal.detach()),split=float(conditional.detach()),rank=float(relative.detach()))
            return .5*normal+.25*(conditional+relative),n
        return evaluate

    def pair_stats(self,logs):
        need(set(logs)==set(self.ids),'training coverage')
        margins=[]
        for left,right in itertools.combinations(sorted(self.ids),2):
            x,y=self.ids[left],self.ids[right]
            if x==y:continue
            j=next(k for k,(a,b) in enumerate(zip(x,y)) if a!=b)
            r=logs[left]['branch'][str(j)]
            s=logs[right]['branch'][str(j)]
            need(r['index']==self.split[x[:j]].index(x[j]) and s['index']==self.split[y[:j]].index(y[j]),'split label')
            u,v=r['index'],s['index']
            a,b=r['logits'],s['logits']
            gap=(a[u]-a[v])-(b[u]-b[v])
            need(math.isfinite(gap),'margin')
            margins.append(gap)
        return dict(n=len(margins),ordered=sum(x>0 for x in margins),ties=margins.count(0),mean=sum(margins)/len(margins))


def summary(records):
    n=0
    on=0
    table={name:dict(count=0,hits=0,sum_nll=0.) for name in ('branch','other')}
    for record in records.values():
        n+=record['n']
        for i,(term,hit) in enumerate(zip(record['nll'],record['right'],strict=True)):
            tag='branch' if str(i) in record['branch'] else 'other'
            t=table[tag]
            t['count']+=1
            t['hits']+=int(hit)
            t['sum_nll']+=term
            on+=hit
    return dict(**table,n=n,hits=on,nll=sum(item['sum_nll'] for item in table.values())/n)
