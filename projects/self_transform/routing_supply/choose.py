"""PLAN.md, "Which unit goes on". Decides only on cases settled (first change plus 30 days) before 2018-01-01, one for each group of linked issues. The links may run through later cases; the last line repeats the choice without those. All eligible cases decide; the count without fast accounts is only shown. Prints counts, never a text."""
import json,collections
U=collections.defaultdict(list)
for l in open('cases.jsonl'):
    r=json.loads(l); U[(r['p'],r['k'])].append((r['known'],r['label'],r['setter'],r['secs'],r['id'],r['links'],r['date']))
rows=[]; RAW={}
for u,R in U.items():
    par={r[4]:r[4] for r in R}
    def find(x):
        while par[x]!=x: par[x]=par[par[x]];x=par[x]
        return x
    for r in R:
        for l in r[5]:
            if l in par: par[find(l)]=find(r[4])
    raw=[r for r in R if r[0]<'2018-01-01']; m=max(collections.Counter(r[1] for r in raw).values(),default=0); RAW[u]=(len(raw),len({r[1] for r in raw}),round(m/len(raw),3) if raw else 0,3*m<=len(raw))
    seen=set(); R=[r for r in sorted(R,key=lambda r:(r[6],int(r[4].rsplit('-',1)[1]))) if not(find(r[4]) in seen or seen.add(find(r[4])))]
    e=[r for r in R if r[0]<'2018-01-01']; s=collections.defaultdict(list); [s[r[2]].append(r[3]<=60) for r in e]
    fast={a for a,v in s.items() if len(v)>=20 and sum(v)*2>len(v)}; e2=[r for r in e if r[2] not in fast]
    def sm(e): L=collections.Counter(r[1] for r in e); m=L.most_common(1)[0][1] if e else 0; return (len(e),len(L),round(m/len(e),3) if e else 0,sum(v>=10 for v in L.values()),3*m<=len(e))
    a,b=sm(e),sm(e2); ok=lambda x:x[0]>=1000 and 10<=x[1]<=80 and x[4]
    rows.append((u,a,b,ok(a),ok(b),len(e2) and len(R)-len(e),len(s)))
rows.sort(key=lambda r:(-r[3],-r[1][0],r[0])); print(len(U),'units;',sum(r[3] for r in rows),'pass;',sum(r[4] for r in rows),'would without the fast accounts')
print('unit | early cases, values, top share, values seen 10+, at most a third | the same without fast accounts | pass with / without | later cases | setters')
for r in rows[:25]: print(' / '.join(r[0]),'|',r[1],'|',r[2],'|',r[3],r[4],'|',r[5],'|',r[6])
g=sorted((u for u,x in RAW.items() if x[0]>=1000 and 10<=x[1]<=80 and x[3]),key=lambda u:(-RAW[u][0],u)); print('before grouping linked issues,',len(g),'pass; first two:',[(' / '.join(u),RAW[u]) for u in g[:2]])
def early(R):
    """The same count with only the cases settled before 2018 and only the links among them."""
    R=[r for r in R if r[0]<'2018-01-01']; par={r[4]:r[4] for r in R}
    def find(x):
        while par[x]!=x: par[x]=par[par[x]];x=par[x]
        return x
    for r in R:
        for l in r[5]:
            if l in par: par[find(l)]=find(r[4])
    seen=set(); return collections.Counter(r[1] for r in sorted(R,key=lambda r:(r[6],int(r[4].rsplit('-',1)[1]))) if not(find(r[4]) in seen or seen.add(find(r[4]))))
E={u:early(R) for u,R in U.items()}; q=sorted((u for u,L in E.items() if sum(L.values())>=1000 and 10<=len(L)<=80 and 3*max(L.values())<=sum(L.values())),key=lambda u:-sum(E[u].values()))
print('with links among the early cases only,',len(q),'pass:',[(' / '.join(u),sum(E[u].values()),len(E[u])) for u in q],'| units with another count than above',sum(sum(E[r[0]].values())!=r[1][0] for r in rows))
