import sys,json,importlib.util,collections,sqlite3
from pathlib import Path
def load(n,p):
    s=importlib.util.spec_from_file_location(n,p);m=importlib.util.module_from_spec(s);sys.modules[n]=m;s.loader.exec_module(m);return m
C=load('atis_count',sys.argv[1]);R=load('rival',sys.argv[2]);tr=json.load(open(sys.argv[3]));dv=json.load(open(sys.argv[4]));db=Path(sys.argv[5])
conv=lambda r:C.extract_conventions(r['sql'][0],{str(v['name']):str(v['type']) for v in r['variables']})
seen=set();votes=collections.defaultdict(set)
for r in tr:
    a=conv(r);seen.add(a)
    for k in a:votes[k].add(r['group'])
fam={k for k,v in votes.items() if len(v)>=2}
run=R.engine(db);predict=R.fit(tr);c=collections.Counter();g=collections.defaultdict(set)
for r in dv:
    a=conv(r);new=a not in seen and a<=fam
    d={v['name']:v['example'] for v in r['variables']}
    for s in r['sentences']:
        vals={**d,**s['variables']};first=run(R.render(r['sql'][0],vals))
        if type(first)!=frozenset or not new:continue
        hit=run(predict(R.plain(s['text'],vals)))==first
        for n,m in(('new by 1A',True),('new by 1A, official answer has rows',bool(first))):
            if m:
                c[n,'N']+=1;c[n,'right']+=hit;g[n].add(r['group'])
for n in g:print(n,'| N',c[n,'N'],'right',c[n,'right'],'missed',c[n,'N']-c[n,'right'],'| groups',len(g[n]))
# train-only cover, written out for the real tokenizer
items=[]
for r in tr:
    a=conv(r)
    for s in r['sentences']:
        items.append({'primary_conventions':a,'realized_text':R.material(s['text'],s['variables']),'primary_sql':r['sql'][0]})
cov=C.greedy_train_cover(items,fam)
con=sqlite3.connect(f'file:{db}?mode=ro',uri=True)
ddl='\n'.join(x[0] for x in con.execute("select sql from sqlite_master where type='table' and sql is not null order by name"))
ex='\n\n'.join(f"Q: {i['realized_text']}\nSQL: {i['primary_sql']}" for i in cov)
import re
short=re.sub(r'\b([A-Z_]+)alias(\d+)\b',lambda m:''.join(w[0] for w in m[1].split('_')).lower()+m[2],ex)
json.dump({'schema':ddl,'examples':ex,'examples, short table names':short},open('cover.json','w'));print('cover examples',len(cov),'bytes',{k:len(v) for k,v in json.load(open('cover.json')).items()})
