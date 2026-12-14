"""Independent CPU outcome check. Reads scores and the prehashed IDs, never imports the optimizer."""
import hashlib,json,math,sys
from pathlib import Path

TASK=('channel','state')


def require(ok,why):
    if not ok:raise ValueError(why)


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def key(x):
    return sha(json.dumps(x,sort_keys=True,separators=(',',':')).encode())


def winner(x):
    require(len(x) in (2,4) and all(math.isfinite(q) for q in x),'scores')
    return x.index(max(x))


def bit(z,skill):
    return z//2 if skill=='channel' else z%2 if skill=='state' else z


def unpack(plan,panel,name='dev'):
    rows=plan[name]
    n=len(rows)
    require(panel['ids']==[r['index'] for r in rows] and len(set(panel['ids']))==n==64,'row sequence')
    require(len(panel['scores'])==len(panel['winners'])==n and all(len(x)==4 for x in panel['scores']),'four logits')
    require(all(i in range(200058) for i in panel['winners']),'vocabulary')
    require(sum(s['num'] for s in panel['logs'])==n and panel['sha']==key([s['sha'] for s in panel['logs']]),'trace')
    require(all(b['num']<=b['nodes']<=b['context'] and b['nodes']<=900 for b in panel['logs']),'tokens')
    pred=[winner(v) for v in panel['scores']]
    require(all(y not in range(32,36) or x==y-32 for x,y in zip(pred,panel['winners'])),'decoder disagreement')
    return pred


def classify(panel,yhat,gold,base,skill):
    require(len(yhat)==len(gold)==len(base)>0,'answers')
    pred=[bit(y,skill) for y in yhat]
    base=[bit(y,skill) for y in base]
    k=2 if skill in TASK else 4
    table=[[0]*k for _ in range(k)]
    for x,y in zip(gold,pred,strict=True):table[x][y]+=1
    plus=[i for i,(x,y,z) in enumerate(zip(gold,pred,base)) if x==y and x!=z]
    minus=[i for i,(x,y,z) in enumerate(zip(gold,pred,base)) if x!=y and x==z]
    result=dict(n=len(gold),hit=sum(table[j][j] for j in range(k)),table=table,
                net=len(plus)-len(minus),added=plus,lost=minus,
                counts=[sum(row[j] for row in table) for j in range(k)])
    if panel is not None:
        result['free']=sum(y in range(32,36) and bit(y-32,skill)==x
                           for x,y in zip(gold,panel['winners']))
    return result


def costs(panel):
    return {f:math.fsum(r[f] for r in panel['logs']) for f in ('context','nodes','model_s','head_s','paths_s')}


def evaluate(plan,guesses,base,panel=None):
    require(all(type(z)==int and z in range(4) for z in guesses),'invalid decision')
    report={k:classify(panel,guesses,[bit(r['gold'],k) for r in plan['dev']],base,k)
            for k in (*TASK,'joint')}
    if panel:report['cost']=costs(panel)
    return report


def retention(questions,base,panel):
    def hits(p):
        require(p['ids']==[r['id'] for r in questions] and len(p['scores'])==16,'retention cases')
        require(p['digest']==base['digest'],'factual prompt')
        tags=[int(r['gold']=='NO') for r in questions]
        return ([a==winner(v) for a,v in zip(tags,p['scores'],strict=True)],
                [w==(145914 if a else 146946) for a,w in zip(tags,p['winners'],strict=True)])
    old,of=hits(base)
    new,nf=hits(panel)
    return dict(hit=sum(new),free=sum(nf),prior=sum(old),prior_free=sum(of),
                lost=[i for i,(a,b) in enumerate(zip(old,new)) if a and not b],
                added=[i for i,(a,b) in enumerate(zip(old,new)) if not a and b],
                lost_free=[i for i,(a,b) in enumerate(zip(of,nf)) if a and not b])


def fit_trace(plan,task,start,trace):
    rows=plan[task]
    labels={r['index']:r['gold'] for r in rows}
    def schedule(epoch):
        def ids(y):
            v=sorted((q for q in rows if q['gold']==y),
                     key=lambda q:sha(('IW12/batch/%s/%s'%(epoch,q['sha'])).encode()))
            return [q['index'] for q in v]
        meld=[i for pair in zip(ids(0),ids(1),strict=True) for i in pair]
        return [meld[i:i+8] for i in range(0,64,8)]
    require(start['inputs']==64 and key(schedule(0))==start['sha'],'initial')
    calls=start['taps']
    require([calls[str(k)]['calls'] for k in (11,17,23)]==[3,3,1] and
            all(0<=c['relative']<.0001 for c in calls.values()),'tied gradient')
    order=[b for j in range(1,4) for b in schedule(j)]
    require(len(trace)==24 and [s['ids'] for s in trace]==order,'order')
    for j,s in enumerate(trace):
        require(j==s['step'] and s['epoch']==j//8+1 and math.isfinite(s['grad']) and
                math.isfinite(s['loss']) and s['loss']>=0 and 0<=s['measure']<=8 and
                sum(labels[i] for i in s['ids'])==4,'feedback')
    return dict(examples=256,initial=start['initial'],last_epoch=sum(s['loss'] for s in trace[16:])/8,
                charged_s=start['total_s']+sum(s['s'] for s in trace))


def together(y0,y1,joint,plan):
    pred=[bit(a,'channel')*2+bit(b,'state') for a,b in zip(y0,y1,strict=True)]
    gold=[r['gold'] for r in plan['dev']]
    def correct(x):return {i for i,z in enumerate(x) if z==gold[i]}
    hit=correct(joint)
    oracle=correct(pred)
    return dict(separate=len(oracle),joint=len(hit),both_singles_lost=sorted(oracle-hit),
                gained=sorted(hit-oracle),added_vs_solo_channel=sorted(hit-correct(y0)),
                added_vs_solo_state=sorted(hit-correct(y1)))


def judge(folder,assets):
    path=Path(folder)
    def data(k):return read(path/(k+'.json'))
    plan=read(Path(assets)/'manifest12.json')['parts']
    q=read(Path(assets)/'retain.json')
    start,finish=data('start'),data('final')
    require(start['probe']['sha']==finish['logit_sha']==start['verified_prefix'] and
            start['root']==finish['sha'] and start['threads']==6,'base state')
    b=data('base')
    initial=unpack(plan,b['dev'])
    arms={'raw':evaluate(plan,initial,initial,b['dev'])}
    for name in ('rule','shots'):
        r=data(name)
        arms[name]=evaluate(plan,unpack(plan,r),initial,r)
    for name,y in data('external')['guesses'].items():arms[name]=evaluate(plan,y,initial)
    passed=[]
    for version in ('float','byte'):
        pred={}
        for task in (*TASK,'joint'):
            name=version+'-'+task
            run=data(name)
            require(run['sha']==start['root'] and run['dev']['digest']==b['dev']['digest'],'same base and context')
            p=pred[task]=unpack(plan,run['dev'])
            v=arms[name]=evaluate(plan,p,initial,run['dev'])
            v['retention']=retention(q,start['probe'],run['retention'])
            if task in TASK:
                fit=data(name+'-fit')
                raw=(path/(name+'.bin')).read_bytes()
                require(fit['packet']['size']==len(raw)==(258096 if version=='float' else 32352) and
                        sha(raw)==fit['packet']['sha'] and sha(raw[:-32])==raw[-32:].hex(),'factor transport')
                v['training']=fit_trace(plan,task,data(task+'-initial'),fit['trace'])
                v['fit']=classify(run['fit'],unpack(plan,run['fit'],task),
                          [row['gold'] for row in plan[task]],unpack(plan,b[task],task),task)
                if version=='float':
                    v['admit']=v[task]['hit']>=48 and v[task]['net']>=12 and len(v['retention']['lost'])<=1
                    if v['admit']:passed.append(task)
            else:v['composition']=together(pred['channel'],pred['state'],pred['joint'],plan)
    return dict(admitted=passed,arms=arms,session=finish)


if __name__=='__main__':
    print(json.dumps(judge(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
