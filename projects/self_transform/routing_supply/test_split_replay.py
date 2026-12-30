"""Made-up cases for split.py, choose.py and replay.py. usage: python3 test_split_replay.py"""
import json,random,subprocess,sys,tempfile,os,datetime as dt
from pathlib import Path
here=Path(__file__).resolve().parent; t0=dt.date(2012,1,1); r=random.Random(5)
def run(d,*a):
    p=subprocess.run([sys.executable,str(here/a[0]),*a[1:]],cwd=d,capture_output=True,text=True); assert p.returncode==0,p.stderr[-800:]; return p.stdout
def day(i): return (t0+dt.timedelta(i)).isoformat()
with tempfile.TemporaryDirectory() as d:                                                               # split.py: one link of each kind, and a renamed value
    words=[f'w{i}' for i in range(3000)]; T=[' '.join(r.sample(words,20)) for _ in range(4000)]; T[10]=T[9]+' extra'; T[21]=' '.join(T[20].split()[:15]+['q1','q2','q3']); V=[str(r.randrange(12)) for _ in T]
    with open(d+'/cases.jsonl','w') as f:
        for i,x in enumerate(T): f.write(json.dumps(dict(p='T/A',k='Component',id=f'A-{i+1}',date=day(i//2),known=day(i//2+31),rep=7 if i in(20,21) else 1000+i,setter=1,secs=99,text=x,label=V[i],name=('old ' if i<500 else 'new ')+V[i],links=['A-31'] if i==40 else []))+'\n')
    out=run(d,'split.py','T/A','Component','--write','open','closed'); j=json.loads(out[:out.index('\nnames at')]); assert j['groups']==3997 and j['links']=={'linked':1,'overlap .8':1,'one reporter, .5':1},j
    H,D,C=([json.loads(l) for l in open(d+p)] for p in('/open/history.jsonl','/open/dev.jsonl','/closed/closed.jsonl')); assert (len(H),len(D),len(C))==(j['history'],j['dev'],j['closed']) and min(len(H),len(D),len(C))>0
    K=[json.loads(l) for l in open(d+'/open/known.jsonl')]; assert {x['id'] for x in K}=={x['id'] for x in H+D}
    assert max(x['date'] for x in H)<min(x['date'] for x in D)<=max(x['date'] for x in D)<min(x['date'] for x in C) and not {x['group'] for x in H+D}&{x['group'] for x in C}
    assert all(n.startswith('new ') for n in json.load(open(d+'/names.json'))['dev'].values()); assert '1 pass;' in run(d,'choose.py')
    late=[dict(json.loads(l),date='2011-12-31' if i<1010 else '2017-01-01',known='2012-02-01',links=[],label=str(i%11)) for i,l in enumerate(open(d+'/cases.jsonl')) if i<1000]; late.append(dict(late[0],id='A-9999',date='2020-01-01',known='2020-02-01',links=['A-1','A-2']))
    with open(d+'/cases.jsonl','w') as f: [f.write(json.dumps(x)+'\n') for x in late]
    out=run(d,'choose.py').strip().split('\n'); assert '0 pass;' in out[0] and 'only, 1 pass:' in out[-1] and out[-1].endswith('than above 1'),out               # 1,000 early cases, two of them joined by a case of 2020
    print('PASS split.py and choose.py')
with tempfile.TemporaryDirectory() as d:                                                               # replay.py: 30% of one value always looks like another
    W={v:[f'{v}{i}' for i in range(30)] for v in('ax','bx','cx')}; common=[f'c{i}' for i in range(200)]; f={k:open(f'{d}/{k}.jsonl','w') for k in('h','d','c')}
    for i in range(1400):
        v=r.choice(sorted(W)); x=dict(id=f'A-{i+1}',date=day(i),group=str(i),text=' '.join(r.sample(W['ax' if v=='bx' and r.random()<.3 else v],6)+r.sample(common,6)),label=v); f['c'].write(json.dumps(dict(id=x['id'],known=day(i+31)))+'\n'); f['h' if i<1000 else 'd'].write(json.dumps(x)+'\n')
    [x.close() for x in f.values()]; a=run(d,'replay.py','h.jsonl','d.jsonl','c.jsonl'); l=[x for x in a.split('\n') if x.startswith('nearest average')][0]; m=l.split('missed ')[1].split(' ')[0]; assert int(m)>10 and f'seen once before {m}, twice {m}, five times {m}' in l,l
    with open(d+'/c.jsonl','a') as g: g.write(json.dumps(dict(id='A-1',known='2020-01-01'))+'\n')
    assert subprocess.run([sys.executable,str(here/'replay.py'),'h.jsonl','d.jsonl','c.jsonl'],cwd=d,capture_output=True).returncode!=0; print('PASS replay.py')
