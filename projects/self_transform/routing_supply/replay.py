"""PLAN.md, row 8. The nearest average has the weights of count.py: plain word counts times idf. usage: replay.py HISTORY.jsonl DEV.jsonl CASES.jsonl
Each program is replayed by filing date inside the history: it knows only cases settled before the month of the request began. Each mistake is noted with its settling day.
On development every program is fitted once on the whole history. A miss is 'repeated' if the same wrong value for the same right value was noted before the request's day. Prints counts only.
Then the same for the nearest average with the right values shuffled 400 times among its misses, never equal to the wrong guess."""
import json,re,math,collections,sys,random
J=lambda p:[json.loads(l) for l in open(p)]
h,d,cs=(J(p) for p in sys.argv[1:4]); known={}
for r in cs:
    assert r['id'] not in known or known[r['id']]==r['known'],'two settling days for one id: pass the cases of one unit only'
    known[r['id']]=r['known']
tok=lambda r:collections.Counter(re.findall(r'[a-z0-9]+',r['text'].lower())); X={r['id']:tok(r) for r in h+d}
class M:
    def __init__(s,T):
        s.T=T; n=len(T); df=collections.Counter(w for r in T for w in X[r['id']]); s.idf={w:math.log((1+n)/(1+c))+1 for w,c in df.items()}; s.none=math.log(1+n)+1
        s.C=collections.defaultdict(collections.Counter); s.post=collections.defaultdict(list); s.nw=collections.defaultdict(collections.Counter); s.nc=collections.Counter(r['label'] for r in T); s.V=len(df)
        for i,r in enumerate(T):
            for w,x in s.unit(X[r['id']]).items(): s.C[r['label']][w]+=x; s.post[w].append((i,x))
            for w,c in X[r['id']].items(): s.nw[r['label']][w]+=c
        s.N={l:math.sqrt(sum(y*y for y in c.values())) for l,c in s.C.items()}; s.L={l:sum(c.values()) for l,c in s.nw.items()}
    def unit(s,c): v={w:t*s.idf[w] for w,t in c.items() if w in s.idf}; z=math.sqrt(sum(x*x for x in v.values())) or 1; return {w:x/z for w,x in v.items()}
    def __call__(s,r):
        q=s.unit(X[r['id']]); o={}
        a={l:sum(x*c.get(w,0) for w,x in q.items())/s.N[l] for l,c in s.C.items()}; o['nearest average']=sorted(a,key=lambda l:(-a[l],l))
        b=collections.defaultdict(float)
        for w,x in q.items():
            for i,y in s.post.get(w,()): b[i]+=x*y
        near=sorted(b,key=lambda i:(-b[i],i))[:4]; v=collections.defaultdict(float)
        for i in near: v[s.T[i]['label']]+=b[i]
        o['vote of four']=sorted(v,key=lambda l:(-v[l],l)) or [s.nc.most_common(1)[0][0]]
        t=len(s.T); z={l:math.log(s.nc[l]/t)+sum(c*math.log((s.nw[l].get(w,0)+.1)/(s.L[l]+.1*s.V)) for w,c in X[r['id']].items() if w in s.idf) for l in s.nc}; o['word counts']=sorted(z,key=lambda l:(-z[l],l)); return o
P=collections.defaultdict(list); n=collections.Counter(); m=None; mo=None
for r in sorted(h,key=lambda r:(r['date'],r['id'])):
    if r['date'][:7]!=mo:
        mo=r['date'][:7]; T=[x for x in h if known[x['id']]<mo+'-01']; m=M(T) if len(T)>=100 else None
    if m is None: continue
    for k,g in m(r).items():
        n[k]+=1
        if g[0]!=r['label']: P[k,g[0],r['label']].append(known[r['id']])
F=M(h); H=set(F.nc); D=[r for r in d if r['label'] in H]; G=[F(r) for r in D]; print('history',len(h),'replayed',max(n.values(),default=0),'| values',len(H),'| development scored',len(D))
for k in('nearest average','vote of four','word counts'):
    miss=[i for i,r in enumerate(D) if G[i][k][0]!=r['label']]; rep=lambda q:sum(sum(t<D[i]['date'] for t in P.get((k,G[i][k][0],D[i]['label']),()))>=q for i in miss)
    print(f"{k:16} right {len(D)-len(miss)} | missed {len(miss)} | REPEATED: seen once before {rep(1)}, twice {rep(2)}, five times {rep(5)} | right value among its first five, of the misses {sum(D[i]['label'] in G[i][k][:5] for i in miss)} | different mistakes noted {sum(1 for a in P if a[0]==k)}")
r=random.Random(1); k='nearest average'; miss=[(G[i][k][0],x['label'],x['date']) for i,x in enumerate(D) if G[i][k][0]!=x['label']]; N={a[1:]:t for a,t in P.items() if a[0]==k}; R=[]
count=lambda M_:[sum(sum(t<day for t in N.get((g,v),()))>=q for g,v,day in M_) for q in(1,2,5)]; real=count(miss)
for _ in range(100000):
    if len(R)==400: break
    L=[v for _,v,_ in miss]; r.shuffle(L)
    for i,(g,_,_) in enumerate(miss):
        if L[i]==g:
            for _ in range(200):
                j=r.randrange(len(L))
                if L[j]!=g and L[i]!=miss[j][0]: L[i],L[j]=L[j],L[i]; break
    if all(L[i]!=m_[0] for i,m_ in enumerate(miss)): R.append(count([(g,L[i],day) for i,(g,_,day) in enumerate(miss)]))
if len(R)==400: print('shuffled 400 times: real',real,'| mean',[round(sum(x[q] for x in R)/400,1) for q in range(3)],'| most',[max(x[q] for x in R) for q in range(3)],'| shuffles at or above the real count',[sum(x[q]>=real[q] for x in R) for q in range(3)])
else: print('no shuffle without a right guess was found often enough')
