"""Recount via Python's standard library, without optimizer, inference or NumPy."""
import sys,math,json,hashlib,struct
from pathlib import Path

NAMES=('solo-S2','binding-S2','solo-S4','binding-S4','binding-S1')
FLOAT=('project','short','near','turn','scaled')
Q=('near_q16','turn_q16','scaled_q16')
RUN=('qbase','lora','integer',*FLOAT,*Q)
SPLITS=('fit','val','keep','more')

def need(ok,why):
    if not ok: raise ValueError(why)

def read(p):
    return json.loads(p.read_bytes())

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def lines(p):
    return [json.loads(row) for row in p.read_text().splitlines()]

def ledger(g,rows,keys,arms):
    result={s:{a:{} for a in arms} for s in SPLITS}
    for r in rows:
        s,a,k=r['split'],r['arm'],r['id']
        x=r['margin']
        need(r['group']==g and s in keys and k in keys[s] and a in arms and
             k not in result[s][a] and type(x) in (float,int) and math.isfinite(x) and abs(x)<=60,'bad observation')
        result[s][a][k]=x
    for s in keys:
        need(all(v.keys()==keys[s].keys() for v in result[s].values()),'missing observations')
    return result

def score(d,b,keys,s):
    need(d.keys()==b.keys()==keys.keys() and all(q['gold'] in ('YES','NO') for q in keys.values()),'labels')
    def right(y):return {k for k,v in y.items() if (v>0)==(keys[k]['gold']=='YES')}
    yes,prev=right(d),right(b)
    out=dict(correct=len(yes),lost=sorted(prev-yes),fixed=sorted(yes-prev))
    if s in ('fit','val'):
        ps={}
        for k,r in keys.items():
            y=ps.setdefault(r['pair'],{})
            need(r['gold'] not in y,'repeated pair label')
            y[r['gold']]=d[k]
        out.update(pairs=sum(y['YES']>0>=y['NO'] for y in ps.values()),
                   ordered=sum(y['YES']>y['NO'] for y in ps.values()))
    return out

def gap(d,u):
    need(d.keys()==u.keys(),'unequal comparison')
    return dict(error=max(abs(d[k]-u[k]) for k in d),changes=sum((y>0)!=(u[k]>0) for k,y in d.items()))

def ok(line):
    return 0<=line['error']<=.001 and line['changes']==0

def summary(group,name):
    lo=group['val']['lora']
    qr=group['val']['integer']
    v=group['val'][name]
    both=('correct','pairs')
    same=all(v[k]>=lo[k] for k in both)
    was=all(lo[k]>qr[k] for k in both)
    strict=all(v[k]>qr[k] for k in both)
    held=not group['keep'][name]['lost']
    return held and same and (not was or strict)

def wins(groups):
    dev={a:all(summary(t,a) for t in groups.values()) for a in (*FLOAT,*Q,'bypass')}
    transfer={a:won and not any(t['more'][a]['lost'] for t in groups.values()) for a,won in dev.items()}
    wins={}
    for g,t in groups.items():
        dev=t['val']
        wins[g]=(not t['keep']['turn']['lost'] and not t['more']['turn']['lost'] and
                 all(dev['turn']['correct']>=dev[a]['correct']+2 and dev['turn']['pairs']>=dev[a]['pairs']+1
                     for a in ('lora','project','near','short')))
    return dict(protected={a:all(summary(t,a) for t in groups.values()) for a in (*FLOAT,*Q,'bypass')},
                transfer=transfer,rotation=wins,binding_win=all(v for k,v in wins.items() if k.startswith('binding-')))

def compute(out,old,roster,keep,more):
    src=read(roster)
    panels={s:{r['id']:r for r in read(p)} for s,p in [('keep',keep),('more',more)]}
    need(len(panels['keep'])==16 and len(panels['more'])==32,'retention sizes')
    trace=lines(out/'progress.jsonl')
    def records(event):return [x for x in trace if x['event']==event]
    base,=records('base')
    finish,=records('complete')
    checks=records('capture')
    locked,=records('lock')
    mark=trace.index(locked)
    need(trace[-1]==finish and base['roots']==finish['roots'] and base['others']==finish['others'],'restoration')
    need(digest(out/'locked.json')==locked['digest'],'freeze')
    frozen=read(out/'locked.json')
    need(set(frozen)==set(NAMES) and [x['group'] for x in records('correction')]==list(NAMES),'roster')
    need([(r['group'],r['split']) for r in checks]==[('all','keep'),*((g,'fit') for g in NAMES),('all','more'),*((g,'val') for g in NAMES)],'captures')
    for i,r in enumerate(trace):
        if r['event'] in ('capture','correction','eval'):
            need((i<mark)==(r['event']=='correction' or r.get('split') in ('keep','fit')),'order')
    scores={}
    replay=[r['score'] for r in checks]
    need([(r['group'],r['arm']) for r in records('eval')]==[(g,a) for g in NAMES for a in RUN],'evaluation count')
    merges=0
    for event in records('eval'):
        g,a=event['group'],event['arm']
        pp=event['profiles']
        need(pp.keys()==set(SPLITS),'profile request set')
        for s,z in pp.items():
            need(('check'in z)==(s=='more' or a=='qbase'),'reference missing')
            if 'check' in z:replay.append(z['check'])
        x,y=event['apply'],event['undo']
        if a in Q:
            need(x['field']==y['field'] and x['stop']==y['start'] and x['start']==y['stop']==base['roots'],'grid inverse')
            need(x['sha']==y['sha']==frozen[g][a[:-4]] and not x['undo'] and y['undo'],'wrong endpoint')
            need(all(-32768<=k['low']<=k['high']<=32767 and k['elements']==3072*2304 for k in (x,y)),'overflow')
            merges+=1
        elif a=='integer':
            need(y['roots']==base['roots'] and x['sha']==y['sha']==frozen[g][a] and not x['inverse'] and y['inverse'],'QR01')
        else:need(x is None and y is None,'unexpected live change')
    detail={}
    for g in NAMES:
        keys={s:{r['id']:r for r in src if r['group']==g and r['split']==s} for s in ('fit','val')}
        need(len(keys['fit'])==48 and len(keys['val'])==32,'policy sizes')
        keys.update(panels)
        path=out/g
        oldpath=old/'runs'/g
        saved=lines(oldpath/'fits.jsonl')+lines(oldpath/'results.jsonl')
        original=ledger(g,[r for r in saved if r['arm'] in RUN],{k:v for k,v in keys.items() if k!='more'},RUN[:3])
        data=ledger(g,lines(path/'margins.jsonl'),keys,RUN)
        oldfit=oldpath/'lora.bin'
        need((frozen[g]['lora'],frozen[g]['integer'])==(digest(oldfit),digest(oldpath/'integer.bin')),'original pins')
        d=read(path/'design.json')
        need(frozen[g]==d['hashes'] and digest(path/'design.json')==next(x['design'] for x in records('correction') if x['group']==g),'wrong fit')
        for a in FLOAT:
            payload=path/(a+'.bin')
            v=payload.read_bytes()
            need(len(v)==86016 and v[36864:]==oldfit.read_bytes()[36864:] and digest(payload)==frozen[g][a],'factor bytes')
            need(all(math.isfinite(x) for x, in struct.iter_unpack('<f',v)),'invalid floats')
        p=d['proof']
        need(0<p['kept']<=1 and abs(p['kept']-1/max(1,p['ratio']))<1e-12 and
             max(p['gram'],p['nuclear_gap'],p['turns']['forward'],p['turns']['reverse'])<1e-8,'turn realization')
        need(all(k['protected']<1e-8 and (a=='project' or k['fit']<1e-8) for a,k in p['effects'].items()),'compatibility')
        scores[g]={}
        for s,dataset in data.items():
            if s!='more':
                for a in RUN[:3]:
                    replay.append(gap(dataset[a],original[s][a]))
            by='lora' if s in ('fit','val') else 'qbase'
            scores[g][s]={a:score(v,dataset['qbase'],keys[s],s) for a,v in dict(dataset,bypass=dataset[by]).items()}
        checks={a:{'keep':gap(data['keep'][a],data['keep']['qbase']),
                   'fit':gap(data['fit'][a],data['fit']['lora'])} for a in (*FLOAT,*Q)}
        detail[g]=dict(fraction=p['kept'],response=checks)
    numeric=all(ok(r) for r in replay)
    interpolation={a:all(ok(t['response'][a]['keep']) and (a=='project' or a=='turn' and t['fraction']<1-1e-12 or
                         ok(t['response'][a]['fit'])) for t in detail.values()) for a in FLOAT}
    return dict(scores=scores,details=detail,seconds=finish['seconds'],peak_rss_kib=max(t['rss_kib'] for t in trace),
                **wins(scores),replay=numeric,replay_max=max(s['error'] for s in replay),
                replay_disagreements=sum(s['changes'] for s in replay),interpolation=interpolation,
                numerical_pass=numeric and all(interpolation.values()),grid_merges=merges)

if __name__=='__main__':
    print(json.dumps(compute(*map(Path,sys.argv[1:])),indent=2,sort_keys=True,allow_nan=False))
