"""From margins to the owner's comparison. No import from the model or any prior scorer."""
import json,math,sys
from pathlib import Path

GROUPS=('solo-S2','binding-S2','solo-S4','binding-S4','binding-S1')
REC=('svd_lora','plain_lora')
LATE=('fixed_one','rank_four')
ALL=REC+LATE+('lora',)
PRIMARY={'walsh512':REC,'coupling':LATE+REC,'integer':('lora',)}
AUX=('translation','placebo','walsh1024','walsh2048','int8_plain','int8_svd')
OO=('translation','coupling','placebo')+LATE
QUERY=('qbase','integer','lora','angles','activation')
SPECTRAL=('walsh512','walsh1024','walsh2048')

def require(x,msg):
    if not x:raise ValueError(msg)
def unique(pairs):
    out=dict(pairs)
    require(len(out)==len(pairs),'duplicate key')
    return out
def read(path):
    result=json.loads(path.read_text(),object_pairs_hook=unique)
    if path.name=='panels.json':
        # Evaluation text was deliberately stripped of its target during fitting.
        ref=read(path.with_name('manifest.json'))
        key=unique([((r['group'],r['split'],r['id']),r) for r in ref])
        require(set(result)==set(GROUPS),'unexpected panel')
        for g,p in result.items():
            for split in ('fit','val'):
                for row in p[split]:
                    tag=(g,split,row['id'])
                    require(tag in key,'unmatched manifest id')
                    source=key.pop(tag)
                    for col in ('pair','gold'):
                        require(row.setdefault(col,source[col])==source[col],'disagrees with manifest')
        require(not key,'unexpected manifest row')
    return result
def rows(path):
    for line in path.read_text().splitlines():
        yield json.loads(line,object_pairs_hook=unique)

def fitted_cut(scores):
    """No evaluation records. Bisection on the mean training probability."""
    require(len(scores)==48,'fitting count')
    left,right=-max(scores.values()),-min(scores.values())
    for _ in range(160):
        point=(left+right)*.5
        if point==left or point==right:break
        grad=math.fsum(.5*math.tanh((x+point)*.5) for x in scores.values())
        if grad==0:return point
        if grad<0:left=point
        else:right=point
    return min((left,right),key=lambda b:abs(math.fsum(math.tanh((x+b)*.5) for x in scores.values())))

def pairs(records,total):
    require(len(records)==total and len({x['id'] for x in records})==total,'input ids')
    by={}
    for r in records:
        target=by.setdefault(r['pair'],{})
        require(r['gold'] in ('YES','NO') and r['gold'] not in target,'bad contrast')
        target[r['gold']]=r['id']
    require(set(by)==set(range(total//2)) and all(len(x)==2 for x in by.values()),'pair index')
    return [(by[i]['YES'],by[i]['NO']) for i in sorted(by)]

def grades(labels,scores,offset=0.):
    require(set(scores)=={k for pair in labels for k in pair},'outcome coverage')
    correct=set();complete=[];ordered=0;loss=0
    for i,(y,n) in enumerate(labels):
        a,b=scores[y]+offset,scores[n]+offset
        if a>0:correct.add(y)
        if b<=0:correct.add(n)
        ordered+=scores[y]>scores[n]
        if a>0>=b:complete.append(i)
        loss+=math.log1p(math.exp(-a))+math.log1p(math.exp(b))
    return dict(correct=len(correct),ordered=ordered,complete_pairs=len(complete),
                bce=loss/(2*len(labels)),offset=offset,right=sorted(correct),whole=complete)

def qualify(fit):
    return fit['ordered']>=22 and fit['bce']<.35

def edge(values,fit,program,arms):
    source=values[program]
    details={}
    for other in arms:
        for tag in (other,other+'_offset'):
            rival=values[tag]
            details[tag]=dict(fixed=sorted(set(source['right'])-set(rival['right'])),
                              lost=sorted(set(rival['right'])-set(source['right'])),
                              pairs_won=sorted(set(source['whole'])-set(rival['whole'])),
                              pairs_lost=sorted(set(rival['whole'])-set(source['whole'])))
    deltas=[source[k]-max(values[a][k] for a in details) for k in ('correct','complete_pairs')]
    trained=[a for a in arms if a!='fixed_one' and qualify(fit[a])]
    leads=min(deltas)>0
    return dict(refs=list(arms),item_lead=deltas[0],pair_lead=deltas[1],
                items_needed=max(0,1-deltas[0]),pairs_needed=max(0,1-deltas[1]),
                leads=leads,fit_refs=trained,beats_fitted_set=leads and bool(trained),cases=details)

def analyze(training,validation,gold,fit,dev,keep):
    tr=pairs(training,48)
    va=pairs(validation,32)
    require(len(gold)==16,'keep size')
    ft={arm:grades(tr,col) for arm,col in fit.items()}
    scored={arm:grades(va,col) for arm,col in dev.items()}
    for arm,col in fit.items():
        scored[arm+'_offset']=grades(va,dev[arm],fitted_cut(col))
    def hits(k):
        require(set(gold)==set(keep[k]),'retention coverage')
        return {uid for uid,label in gold.items() if (keep[k][uid]>0)==(label=='YES')}
    original,qr=hits('q16'),hits('qbase')
    retention={}
    for arm in keep:
        hit=hits(arm)
        retention[arm]=dict(correct=len(hit),lost=sorted(original-hit),lost_grid=sorted(qr-hit))
    entries={}
    for program,arms in PRIMARY.items():
        entries[program]=dict(applicable=edge(scored,ft,program,arms),
          all=edge(scored,ft,program,ALL),
          individually={a:edge(scored,ft,program,(a,)) for a in ALL},
          fit=qualify(ft[program]),broken=sorted(set(retention[program]['lost'])|
           (set(retention[program]['lost_grid']) if program=='integer' else set())))
    return dict(fit=ft,scores=scored,retention=retention,margins=dev,comparisons=entries,
                winning_choices=[a for a,v in entries.items() if v['all']['beats_fitted_set']])

def collect(root,g,panels,retention):
    train,dev,keep={},{},{}
    p=panels[g]
    ids={v['id'] for v in p['fit']}
    require(ids.isdisjoint({v['id'] for v in p['val']}),'split collision')
    gold=unique([(v['id'],v['gold']) for v in retention])
    def add(dest,r,arm=None):
        tag=arm or r['arm']
        col=dest.setdefault(tag,{})
        x=r['margin']
        require(r['group']==g and r['id'] not in col,'duplicate id or wrong group')
        require(type(x) in (int,float) and math.isfinite(x),'nonfinite margin')
        col[r['id']]=x
    for r in rows(root/'duel/fits.jsonl'):
        if r['group']!=g:continue
        if r['step']==25:add(train,r)
        elif r['arm']=='svd_lora' and r['step']==0:add(train,r,'q16')
    for r in rows(root/'duel/results.jsonl'):
        if r['group']==g:add(dev,r)
    for r in rows(root/'signed/predictions.jsonl'):
        if r['group']==g:add(train if r['id'] in ids else dev,r)
    for r in rows(root/'signed/retention.jsonl'):
        if r['group']==g:
            require(gold[r['id']]==r['gold'],'retention labels')
            add(keep,r)
    for folder,methods,file in [('coupling',OO,'fit.jsonl'),('query',QUERY,'fits.jsonl')]:
        base=root/folder/'runs'/g
        for r in rows(base/file):
            require(r['arm'] in methods and r['split']=='fit','training arm')
            add(train,r)
        for r in rows(base/'results.jsonl'):
            require(r['split'] in ('val','keep'),'prediction partition')
            if r['arm'] in methods:add(keep if r['split']=='keep' else dev,r)
    require(set(train)==set(('q16',*SPECTRAL,*OO,*QUERY)) - {'activation'}|set(REC),'fitting roster')
    require(set(keep)==set(('q16',*ALL,*PRIMARY,*AUX,'activation','qbase','angles')),'retention roster')
    return analyze(p['fit'],p['val'],gold,train,dev,keep)

def match(group,report,expected,other):
    for a,x in {**expected['validation'],**other['validation']}.items():
        if a=='restored':continue
        for k in ('correct','complete_pairs','ordered'):
            require(report['scores'][a][k]==x[k],(group,a,k))
        require(abs(report['scores'][a]['offset']-x.get('offset',0.))<1e-9,(group,a,'cutoff'))
    for a,r in report['retention'].items():
        origin=other if a in QUERY else expected
        require(r['correct']==origin['retention'][a]['correct'],(group,a,'retention'))
    for a,x in {**expected['fit'],**other['fit']}.items():
        if a in REC:x=x['25']
        for k in ('correct','complete_pairs','ordered'):
            require(report['fit'][a][k]==x[k],(group,a,'fitting',k))
        require(abs(report['fit'][a]['bce']-x['bce'])<1e-9,'loss')
    e=report['comparisons']
    require(e['integer']['applicable']['beats_fitted_set']==other['over_fit'],'query verdict')
    require(e['coupling']['applicable']['beats_fitted_set']==
            expected['comparisons']['coupling']['over_fitted_adapter_set'],'conditional verdict')
    require(e['walsh512']['applicable']['leads']==
            expected['qualification']['walsh512']['strict_checks']['all_four_local_edges'],'Walsh verdict')

def summary(root):
    panels=read(root/'duel/panels.json')
    retention=read(root/'signed/retain.json')
    first=read(root/'coupling/verdict.json')['groups']
    second=read(root/'query/verdict.json')['groups']
    data={}
    for g in GROUPS:
        r=collect(root,g,panels,retention)
        match(g,r,first[g],second[g])
        data[g]=r
    return dict(groups=data,development_only=True,blind_open=False,proof_of_superiority=False)

if __name__=='__main__':
    print(json.dumps(summary(Path('..')),indent=2,allow_nan=False))
