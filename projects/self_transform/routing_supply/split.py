"""Groups and splits one Jira unit as PLAN.md says: 50, 15 and 35% of the groups by filing date. The shares and links were set before the unit was known. Prints counts only.
usage: split.py 'Tracker/PROJECT' 'Field' [--write FOLDER_OPEN FOLDER_CLOSED]
Groups: linked issues, texts with word overlap of .8, or .5 from one reporter. The earliest stands for its group."""
import json,re,collections,sys,os,math
P,K=sys.argv[1:3]; R=[r for r in map(json.loads,open('cases.jsonl')) if (r['p'],r['k'])==(P,K)]; num=lambda r:int(r['id'].rsplit('-',1)[1]); assert all(r['known']<='2022-01-01' for r in R),'a window ends after the crawl'; R.sort(key=lambda r:(r['date'],num(r))); at={r['id']:x for x,r in enumerate(R)}
W=[frozenset(re.findall(r'[a-z0-9]+',r['text'].lower())) for r in R]; par=list(range(len(R))); links=collections.Counter()
def find(x):
    while par[x]!=x: par[x]=par[par[x]];x=par[x]
    return x
def join(x,y,why):
    links[why]+=1; par[find(x)]=find(y)
J=lambda x,y:len(W[x]&W[y])/(len(W[x]|W[y]) or 1)
for x,r in enumerate(R):
    for l in r['links']:
        if l in at and l!=r['id']: join(x,at[l],'linked')
df=collections.Counter(w for s in W for w in s); post=collections.defaultdict(list); byrep=collections.defaultdict(list)
for x,s in enumerate(W):
    o=sorted(s,key=lambda w:(df[w],w)); pre=o[:len(o)-math.ceil(.8*len(o))+1]; seen=set()          # two sets with overlap .8 share a word here
    for w in pre:
        for y in post[w]:
            if y not in seen:
                seen.add(y)
                if J(x,y)>=.8: join(x,y,'overlap .8')
        post[w].append(x)
    for y in byrep[R[x]['rep']]:
        if .5<=J(x,y)<.8: join(x,y,'one reporter, .5')
    byrep[R[x]['rep']].append(x)
E={}
for x in range(len(R)): E.setdefault(find(x),R[x]); R[x]['group']=R[find(x)]['id']
G=sorted(E.values(),key=lambda r:(r['date'],num(r))); n=len(G); lab=lambda S:{r['label'] for r in S}
c1,c2=G[int(.5*n)]['date'],G[int(.65*n)]['date']; h=[r for r in G if r['date']<c1 and r['known']<c1]; d=[r for r in G if c1<=r['date']<c2 and r['known']<c2]; c=[r for r in G if r['date']>=c2]
H=lab(h); F=H|lab(d); kd=[r for r in d if r['label'] in H]; kc=[r for r in c if r['label'] in F]; top=lambda S:round(collections.Counter(r['label'] for r in S).most_common(1)[0][1]/len(S),3) if S else None
print(json.dumps(dict(unit=[P,K],cases=len(R),groups=n,links=links,borders=[c1,c2],first=G[0]['date'],last=G[-1]['date'],history=len(h),values_in_history=len(H),values_with_10=sum(v>=10 for v in collections.Counter(r['label'] for r in h).values()),dev=len(d),dev_seen=len(kd),closed=len(c),closed_seen=len(kc),closed_new=len(c)-len(kc),unsettled=n-len(h)-len(d)-len(c),top_share=dict(history=top(h),dev=top(d)),reporters=len({r['rep'] for r in G}),setters=len({r['setter'] for r in G})),indent=0))
if '--write' in sys.argv:
    o,z=sys.argv[sys.argv.index('--write')+1:][:2]
    B=collections.defaultdict(dict)
    for r in sorted(R,key=lambda r:(r['known'],r['date'],num(r))):                                   # the name in force: the last one seen in a case settled before the border
        for part,border in(('dev',c1),('closed',c2)):
            if r['known']<border: B[part][r['label']]=r['name']
    json.dump(B,open(os.path.join(os.path.dirname(os.path.abspath(o)),'names.json'),'w'),indent=1,sort_keys=True); print('names at the two borders:',{k:len(v) for k,v in B.items()},'| numbers that had more than one name:',sum(len({r['name'] for r in R if r['label']==l})>1 for l in lab(R)),'| names shared by two numbers:',sum(v>1 for v in collections.Counter(n for n,_ in {(r['name'],r['label']) for r in R}).values()))
    os.makedirs(o,mode=0o700,exist_ok=True)
    with open(o+'/known.jsonl','x') as f:
        for r in sorted(h+d,key=lambda r:r['id']): f.write(json.dumps(dict(id=r['id'],known=r['known']))+'\n')
    for p,S in((o+'/history',h),(o+'/dev',d),(z+'/closed',c)):
        os.makedirs(os.path.dirname(p),mode=0o700,exist_ok=True)
        with open(p+'.jsonl','x') as f:
            for r in S: f.write(json.dumps({k:r[k] for k in('id','date','group','text','label')},ensure_ascii=False)+'\n')
