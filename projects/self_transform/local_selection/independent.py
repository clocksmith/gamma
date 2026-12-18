from zipfile import ZipFile
from io import BytesIO
from hashlib import sha256
import json,sys,subprocess
def raw(n):return subprocess.check_output(['git','show','01b45c5c71dac6ef18bf5ed07a1cff0670425d53:./'+n])
def load(n):return json.loads(raw(n))
def archive(n):return ZipFile(BytesIO(raw(n)))
Z=archive("resident/direct-history.zip")
events=list(map(json.loads,Z.read("events.jsonl").splitlines()))

from math import tanh,exp,prod
from struct import pack,unpack
def f32(x):return unpack('<f',pack('<f',x))[0]
def key(x):return (json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()
def h(x):return sha256(key(x)).hexdigest()
rr=load('receipts/ordinary/predictions.json')['rule']
p=[r for r in events if r['event']=='predicted' and not r['repeat']]
labs=[r for r in events if r['event']=='feedback' and not r['repeat']]
assert [r['i'] for r in p]==[r['i'] for r in labs]==list(range(480))
jobs=sorted({r['job'] for r in p})
assert len(jobs)==20
salt='inkling.local/stream-day-01.20261217'
ids=[]
for r in p:
 j=r['job']
 i=r['i']//20
 ids.append(sorted([f'{j}-{x:02d}' for x in range(1,25)],key=lambda item:h([salt,'item',item]))[i])
assert len(set(ids))==480
def predict(active):
 histories={j:[[],[]] for j in active}
 predictions={}
 for x,y,k in zip(p,labs,ids):
  j=x['job']
  if j not in histories:continue
  af=x['fields']
  gaps=[t['scores'][1]-t['scores'][0] for t in af]
  base=''.join(t['chosen'] for t in af)
  assert base==''.join(str(int(d>0)) for d in gaps)
  sign=[2*int(b)-1 for b in base]
  state=x['proposed']['small']
  assert state['base']==base
  if y['label'] is not None:
   assert x['i']<320
   for u,d,truth in zip(histories[j],gaps,y['label']):
    t=tanh(f32(d)/3)
    u.append((t,2*int(truth)-1-t))
   continue
  assert x['i']>=320 and state['steps']==16
  margin=[tanh(d/3) for d in gaps]
  calibrated=[]
  for row,t in zip(histories[j],margin):
   assert len(row)==16
   a=2+len(row)
   b=sum(v for v,w in row)
   c=2+sum(v*v for v,w in row)
   m=sum(w for v,w in row)
   n=sum(v*w for v,w in row)
   calibrated.append(t+((c*m-b*n)+t*(a*n-b*m))/(a*c-b*b))
  warn=prod(1/(1+exp(-abs(d))) for d in gaps)<0.90
  r=rr[k]
  answers={'base':base,'rule':r,'warn':r if warn else base}
  for nm,arr in [('margin',margin),('cal',calibrated),('int',state['scores'])]:
   switch=[warn and q!=z and s*v<tanh(.5) for s,v,q,z in zip(sign,arr,base,r)]
   answers[nm]=''.join(b if sw else a for a,b,sw in zip(base,r,switch))
   answers[nm+'W']=r if any(switch) else base
  predictions[k]=(warn,answers)
 return predictions
log=predict(jobs)
assert len(log)==160
for j in jobs:assert predict([j])=={k:z for k,z in log.items() if k[:3]==j}
out={name:{k:v[name] for k,(w,v) in log.items()} for name in next(iter(log.values()))[1]}
for name,d in out.items():print(name,sha256(''.join(d.values()).encode('ascii')).hexdigest())
print('flagged',sum(w for w,v in log.values()))
assert out['margin']==load('consult/sweep.json')['later_guesses']
v=load('receipts/open/author/key.json')
b=load('receipts/open/judge/key.json')
c=load('receipts/open/resolver/key.json')
assert set(c)==set(load('receipts/open/judge/ambiguous.json'))|{k for k in v if v[k]!=b[k]}
v.update(c)
assert h(v)=='500e6002cf5732241a4565df5efb3c582b40f12d28577b9310b5e3c15d81ce75'
assert all(v[k]==l['label'] for k,l in zip(ids[:320],labs[:320]))
truth={k:v[k] for k in log}
assert h(truth)=='1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779'
success={n:{k for k in d if d[k]==truth[k]} for n,d in out.items()}
def compare(a,b):
 u,v=success[a],success[b]
 gain=u-v
 loss=v-u
 changed=sum(out[a][k]!=out[b][k] for k in log)
 delta=len(gain)-len(loss)
 per=[sum((k in gain)-(k in loss) for k in log if k[:3]==j) for j in jobs]
 remaining=[delta-q for q in per]
 print(a,b,'win/loss/changed',len(gain),len(loss),changed,'better/tie/worse',sum(t>0 for t in per),per.count(0),sum(t<0 for t in per),'leave',min(remaining),max(remaining),'jobs',per)
 return delta>=2 and min(remaining)>0
for n in out:
 print('score',n,len(success[n]),[sum(out[n][k][i]==truth[k][i] for k in log) for i in (0,1)])
 compare(n,'base')
passes={n:compare('int',n) for n in out if n!='int'}
print('advance',passes['margin'] and passes['cal'])
q=[z for z in map(json.loads,archive("giant/larger-160.zip").read('events.jsonl').splitlines()) if z['event']=='decision']
for arm in ('plain','examples'):
 out[arm]={ids[z['i']]:z['votes'] for z in q if z['arm']==arm}
 assert set(out[arm])==set(log)
 print('qwen',arm,sum(out[arm][k]==truth[k] for k in log))
print('unflagged',sum(not w for w,y in log.values()),'unflagged misses',sum(not w and k not in success['base'] for k,(w,y) in log.items()))
for names in [['base','rule'],['base','rule','examples'],['base','rule','plain'],['base','rule','plain','examples']]:
 for mixed in (False,True):
  def works(k):
   choices=[out[n][k] for n in names]
   if mixed:return all(any(x[i]==truth[k][i] for x in choices) for i in range(2))
   return truth[k] in choices
  attainable={k for k,(w,y) in log.items() if (works(k) if w else k in success['base'])}
  print(names,'mixed',mixed,len(attainable),'additional over int',len(attainable-success['int']),'lost',len(success['int']-attainable),'uncapped',sum(works(k) for k in log))
