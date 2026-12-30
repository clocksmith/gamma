"""PLAN.md, "The count". Reads the mongodump archive as one stream (unzip -p | gzip -dc | scan.py). Writes one line for each issue and field that meets rules 1-6; prints counts only."""
import sys,struct,json,re,collections,datetime as dt,zlib,os
from multiprocessing import Pool
import bson
COLLECT=re.compile(r'^(untriaged|unknown|none|general|other|others|triage|needs triage|unassigned|default|misc|\(?unspecified\)?)$',re.I)
SKIP={'summary','description','status','assignee','reporter','resolution','priority','issuetype','labels','link','attachment','comment','sprint','epic link','fix version','version','parent','rank','environment','security','project','key','workflow','timespent','timeestimate','timeoriginalestimate','worklogid','remotelink'}
ALLOW=re.compile(r'team|category|area|component|subsystem|module|product|domain',re.I); DENY=re.compile(r'status|version|release|sprint|priority|severity|date|owner|lead|label|tag|productivity|approv',re.I)
END=dt.datetime(2022,1,1)                                                                             # every window must be over by then; main() prints when each tracker was stored
EMAIL=re.compile(r'[\w.+-]+@[\w-]+\.\w')
def T(s):
    if isinstance(s,dt.datetime): return s.replace(tzinfo=None)
    m=re.match(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.\d+)?(Z|[+-]\d\d:?\d\d)?',s); t=dt.datetime.fromisoformat(m.group(1)); z=m.group(2)
    if z and z!='Z': h,mi=int(z[1:3]),int(z[-2:]); t-=(1 if z[0]=='+' else -1)*dt.timedelta(hours=h,minutes=mi)
    return t
def who(u): return (u or {}).get('key') or (u or {}).get('name') or (u or {}).get('accountId') or (u or {}).get('displayName') if isinstance(u,dict) else u
def restore(now,ch):
    """The value as filed, or None if the changes don't join up."""
    v=now or ''
    for t,a,b in reversed(ch):
        if (b or '').split()!=v.split(): return None
        v=a or ''
    return v
def sets(now,L):
    """The set of numbers at filing and after each change [(time, set)], rebuilt backward from the set now. None if a change doesn't fit."""
    if not isinstance(now,list) or not all(str(c.get('id') or '').isdigit() for c in now): return None
    cur={str(c['id']) for c in now}; out=[]; part=lambda i,k:str(i.get(k) or '').strip('[] ')
    for t in sorted({x[0] for x in L},reverse=True):
        A,B=({part(x[2],k) for x in L if x[0]==t}-{''} for k in('to','from'))
        if A&B or not A<=cur or B&cur: return None
        out.append((t,frozenset(cur))); cur=(cur-A)|B
    return cur,out[::-1]
def chain(L):
    """Do the changes of a field with one value join up?"""
    return all((x[2].get('toString') or '')==(y[2].get('fromString') or '') for x,y in zip(L,L[1:]))
def one(a):
    ns,raw=a; c=[]; out=[]
    try: d=bson.decode(raw)
    except Exception: return ns,['undecodable'],out
    c.append('issues'); f=d.get('fields') or {}
    if isinstance(d.get('_id'),bson.ObjectId): c.append('at stored='+d['_id'].generation_time.isoformat()[:19])
    if f.get('updated'): c.append('at updated='+T(f['updated']).isoformat())
    g=d.get('changelog') or {}; H=g.get('histories')
    if H is None or g.get('startAt')!=0 or g.get('total')!=len(H): return ns,c+['log incomplete'],out
    c.append('log complete')
    try:
        t0=T(f['created']); rep=who(f.get('reporter')); cr=who(f.get('creator')); E=sorted(((T(h['created']),who(h.get('author')),i) for h in H for i in h.get('items',[])),key=lambda x:x[0])
        S=restore(f.get('summary'),[(t,i.get('fromString'),i.get('toString')) for t,_,i in E if i['field'].lower()=='summary'])
        D=restore(f.get('description'),[(t,i.get('fromString'),i.get('toString')) for t,_,i in E if i['field'].lower()=='description'])
    except Exception: return ns,c+['unreadable'],out
    if S is None or D is None: return ns,c+['text changes do not join'],out
    c.append('text as filed known'); text=S.strip()+'\n'+D.strip()
    if not rep or rep!=cr: return ns,c+['reporter unknown or not the creator'],out
    if not isinstance(f.get('comments'),list): return ns,c+['no list of comments'],out
    c.append('one account, comments present')
    by=collections.defaultdict(list)
    for t,w,i in E:
        k=i['field']
        if k.lower() in SKIP or not ALLOW.search(k) or DENY.search(k): continue
        by[k].append((t,w,i))
    com=f['comments']
    for k,L in by.items():
        t1,w,_=L[0]; first=[x for x in L if x[0]==t1]; i=next((x[2] for x in first if x[2].get('toString')),L[0][2]); val=i.get('toString'); old=[x[2]['fromString'].strip() for x in first if (x[2].get('fromString') or '').strip()]
        if not val or any(not COLLECT.match(o) for o in old) or not str(i.get('to') or '').strip('[] ').isdigit(): continue
        q=['field first set later, from empty']
        same=[x for x in first if x[2].get('toString')]; end=t1+dt.timedelta(30)
        ok=w and w not in(rep,cr) and t1>t0
        if ok:
            q.append('by another account')
            pre=any(T(x['created'])<=t1 for x in com) or any(x[0]<=t1 and x[2]['field'].lower() in('summary','description','attachment','comment') for x in E)
            if not pre:
                q.append('nothing said, attached or changed before')
                if len(same)>1: q.append('several values at once')
                if len(same)==1 and not any(t1<x[0]<=end for x in L) and ',' not in val and not COLLECT.match(val.strip()):
                    q.append('one value, no other change recorded in 30 days'); num=str(i.get('to')).strip('[] '); why=None
                    if k=='Component':
                        s=sets(f.get('components'),L); gone={str(x[2].get('from')).strip('[] ') for x in first if x[2].get('from')}
                        if s is None: why='LOST: the changes do not fit the components now'
                        elif s[0]-gone: why='LOST: had another component at filing'
                        elif s[1][0][1]!={num}: why='LOST: not that component alone'
                    elif not chain(L): why='LOST: the changes do not join'
                    if not why and end>=END: why='LOST: 30 days not over before the end'
                    if why: q.append(why)
                    else: q.append('one value known for 30 days')
                    if D.strip() and 20<=len(text)<=1000 and not EMAIL.search(text):
                        q.append('CASE' if not why else 'would be a case, '+why); out.append(dict(lost=why,p=ns+'/'+d['key'].rsplit('-',1)[0],k=k,id=d['key'],date=t0.date().isoformat(),known=end.date().isoformat(),secs=int((t1-t0).total_seconds()),setter=zlib.crc32(str(w).encode()),rep=zlib.crc32(str(rep).encode()),text=text,label=str(i.get('to')).strip('[] '),name=val.strip(),links=[(l.get('outwardIssue') or l.get('inwardIssue') or {}).get('key') for l in f.get('issuelinks') or []]))
        c+=[f'{k}|{x}' for x in q]
    return ns,c,out
def stream(I):
    """mongodump archive: magic, prelude documents up to a terminator, then blocks: header document, documents, terminator."""
    rd=I.read
    assert struct.unpack('<I',rd(4))[0]==0x8199e26d,'not a mongodump archive'
    def doc():
        n=rd(4);
        if len(n)<4: return None
        l=struct.unpack('<i',n)[0]
        return b'' if l==-1 else n+rd(l-4)
    while doc(): pass
    while True:
        h=doc()
        if h is None: return
        ns=bson.decode(h); name=ns.get('collection','?')
        while True:
            x=doc()
            if not x: break
            yield name,x
def main(src=None):
    N=collections.defaultdict(collections.Counter); n=0; lim=int(os.environ.get('LIMIT','0'))
    S={}
    def docs():
        for m,x in enumerate((src or stream)(sys.stdin.buffer)):
            if lim and m>=lim: return
            yield x
    with Pool(3) as p, open('cases.jsonl','w') as f, open('lost.jsonl','w') as z:
        for ns,c,out in p.imap(one,docs(),64):
            for x in c:
                if x.startswith('at '): k,v=x[3:].split('='); a=S.setdefault(ns,{}); a[k]=(min if k=='stored' else max)(a.get(k,v),v)
            c=[x for x in c if not x.startswith('at ')]
            N[ns].update(x for x in c if '|' not in x); n+=1
            for x in c:
                if '|' in x: N[ns+' FIELDS'][x]+=1
            for r in out: why=r.pop('lost'); (z if why else f).write(json.dumps(dict(r,why=why) if why else r,ensure_ascii=False)+'\n')
            if n%200000==0: print(n,flush=True,file=sys.stderr)
    json.dump({k:dict(v) for k,v in N.items()},open('funnel.json','w'),indent=1)
    for k,v in sorted(N.items()):
        if not k.endswith('FIELDS'): print(k,dict(v),'| first stored, last change:',S.get(k))
if __name__=='__main__': main()
