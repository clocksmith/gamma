"""Every reference counts for the conventions, finished or not; interrupted dev answers get more time. Totals only.
python3 full.py atis_count.py atis_atoms.py rival.py TRAIN DEV DB SECONDS"""
import sys,json,importlib.util,collections,sqlite3,time
from pathlib import Path
def load(n,p):
    s=importlib.util.spec_from_file_location(n,p);m=importlib.util.module_from_spec(s);sys.modules[n]=m;s.loader.exec_module(m);return m
C,A,R=(load(n,p) for n,p in zip(('atis_count','atoms','rival'),sys.argv[1:4]))
tr,dv=(json.load(open(p)) for p in sys.argv[4:6]);db=Path(sys.argv[6]);LIM=float(sys.argv[7])
src=sqlite3.connect(db.resolve().as_uri()+'?mode=ro&immutable=1',uri=True);con=sqlite3.connect(':memory:');src.backup(con);con.execute('pragma query_only=ON')
end=[0];con.set_progress_handler(lambda:time.time()>end[0],10000);cache={}
def slow(q):
    if q not in cache:
        end[0]=time.time()+LIM
        try:cache[q]=frozenset(con.execute(q))
        except sqlite3.OperationalError as e:cache[q]='cap' if 'interrupt' in str(e) else 'error'
    return cache[q]
ins=A.inspector(db);run=R.engine(db);predict=R.fit(tr)
def b(r):
    d={v['name']:v['example'] for v in r['variables']};s=r['sentences'][0]
    return [o[0] for o in (ins(A.render(q,{**d,**s['variables']})) for q in r['sql']) if o]
def a(r): return [C.extract_conventions(r['sql'][0],{str(v['name']):str(v['type']) for v in r['variables']})]
new={}
for name,f in(('1B',b),('1A',a)):
    seen=set();votes=collections.defaultdict(set)
    for r in tr:
        for s in f(r):
            seen.add(s)
            for k in s:votes[k].add(r['group'])
    fam={k for k,v in votes.items() if len(v)>=2}
    for r in dv:
        x=f(r);e=bool(x) and all(s<=fam and s not in seen for s in x)
        new[name,r['group']]=e
        if name=='1B':new['1B stricter',r['group']]=e and not any(s<t for s in x for t in seen)
c=collections.Counter()
for r in dv:
    d={v['name']:v['example'] for v in r['variables']}
    m=[n for n in('1B','1B stricter','1A') if new[n,r['group']]];m+=['either']*bool(m)+['both']*('1B' in m and '1A' in m)
    for s in r['sentences']:
        vals={**d,**s['variables']};q=R.render(r['sql'][0],vals);first=run(q);late=first=='cap'
        if late:first=slow(q)
        c['never finished']+=first=='cap';known=type(first)==frozenset
        p=R.plain(s['text'],vals);o=predict(p)
        hit=known and o is not None and (slow(o) if late else run(o))==first
        c['late, finished']+=late and known;c['late, right']+=late and hit
        for n in m+['every question']:
            c[n,'1 all']+=1;c[n,'2 unknown']+=not known
            if known:
                k='rows' if first else 'empty'
                c[n,'3 '+k]+=1;c[n,'4 '+k+', missed']+=not hit
for k,v in sorted(c.items(),key=str):print(v,k)
