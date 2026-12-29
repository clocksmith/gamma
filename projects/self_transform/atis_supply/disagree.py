import json,sys,importlib.util,sqlite3,collections
s=importlib.util.spec_from_file_location('a',sys.argv[1]);a=importlib.util.module_from_spec(s);s.loader.exec_module(a)
con=sqlite3.connect('file:'+sys.argv[3]+'?mode=ro&immutable=1',uri=True);con.execute('pragma query_only=ON')
n=[0]
def tick(): n[0]+=1; return n[0]>3000
con.set_progress_handler(tick,10000); cache={}
def run(q):
    if q not in cache:
        n[0]=0
        try: cache[q]=frozenset(con.execute(q).fetchall())
        except sqlite3.Error: cache[q]=None
    return cache[q]
c=collections.Counter()
for r in json.load(open(sys.argv[2])):
    d={v['name']:v['example'] for v in r['variables']}
    for x in r['sentences']:
        R=[run(a.render(q,{**d,**x['variables']})) for q in r['sql']]
        ok=[v for v in R if v is not None]; c['questions']+=1
        c['several references']+=len(R)>1
        c['references disagree']+=len(set(ok))>1
        c['first runs']+=R[0] is not None
        c['first empty']+=R[0] is not None and not R[0]
        c['first empty, another not']+=R[0] is not None and not R[0] and any(ok)
        c['usable: first runs, not empty, all agree']+=bool(R[0]) and len(set(ok))==1
        c['first runs and not empty']+=bool(R[0])
for k,v in c.items(): print(v,k)
