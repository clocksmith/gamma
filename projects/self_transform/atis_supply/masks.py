import sys,json,importlib.util,collections
from pathlib import Path
def load(n,p):
    s=importlib.util.spec_from_file_location(n,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
A=load('atoms',sys.argv[1]);R=load('rival',sys.argv[2]);tr=json.load(open(sys.argv[3]));dv=json.load(open(sys.argv[4]));db=Path(sys.argv[5])
ins=A.inspector(db);train,_,_=A.collect(tr,'train',ins)
ref=set();votes=collections.defaultdict(set)
for g,alts,_,_ in train:
    for a in alts:
        ref.add(a)
        for k in a:votes[k].add(g)
fam={k for k,v in votes.items() if len(v)>=2}
run=R.engine(db);predict=R.fit(tr);c=collections.Counter();fams=collections.defaultdict(set)
for r in dv:
    d={v['name']:v['example'] for v in r['variables']}
    for s in r['sentences']:
        vals={**d,**s['variables']};qs=[R.render(q,vals) for q in r['sql']];first=run(qs[0])
        if type(first)!=frozenset: continue
        ok=[v[0] for v in map(ins,qs) if v is not None and v[1] is not None]
        eq=bool(ok) and all(a<=fam and a not in ref for a in ok)
        cont=eq and not any(a<t for a in ok for t in ref)
        allr=[run(q) for q in qs];clean=bool(first) and len(set(allr))==1
        hit=run(predict(R.plain(s['text'],vals)))==first
        for n,m in (('all',True),('all, references agree and return rows',clean),('new, published wording',eq),('new, 1B stricter',cont),('new, published wording, references agree and return rows',eq and clean)):
            if m:
                c[n,'N']+=1;c[n,'right']+=hit
                if not hit:fams[n].add(r['group'])
for n in dict.fromkeys(k[0] for k in c):print(n,'| N',c[n,'N'],'right',c[n,'right'],'missed',c[n,'N']-c[n,'right'],'| groups among misses',len(fams[n]))
