"""Pure Python, no inference or training imports. Recount all five groups from raw scores."""
import sys,json,math
from pathlib import Path
import score_duel as d
import score_signed as signed
from score_duel import require

TRAIN=('qbase','integer','lora','angles')
DEV=TRAIN+('activation','restored')
KEYS=('correct','complete_pairs')
BASELINE=('q16','qbase')

def bucket(lines,g,split,arms,ids):
    data={a:{} for a in arms}
    for row in lines:
        require(row.keys()=={'arm','id','group','split','margin'},'fields')
        require(row['group']==g and row['split']==split,'scope')
        x,k,a=row['margin'],row['id'],row['arm']
        require(a in data and k in ids and k not in data[a],'unexpected or repeated score')
        require(type(x) in (int,float) and math.isfinite(x) and abs(x)<=60.,'invalid score')
        data[a][k]=x
    require(all(set(b)==ids for b in data.values()),'omitted scores')
    if 'restored' in data:require(data['qbase']==data['restored'],'undo changed scores')
    return data

def compare(a,b):
    changed=sorted(k for k in a if (a[k]>0)!=(b[k]>0))
    return dict(max_absolute=max(abs(a[k]-b[k]) for k in a),switched=len(changed),ids=changed)

def evaluate(group,pairs,fit,test,stay,gold,original_keep,reference,prev):
    vp,fp=pairs[group,'val'],pairs[group,'fit']
    labels={};dev={};train={};keep={}
    def hits(values):
        return {key for key,z in values.items() if (z>0)==(gold[key]=='YES')}
    original_correct=hits(original_keep)
    grid_correct=hits(stay['qbase'])
    base=d.right_ids(vp,reference,0.)
    unedited=prev['validation']
    require(len(base)==unedited['q16']['correct'],'different baseline')
    for arm in TRAIN:
        v=fit[arm]
        train[arm]=d.metrics(fp,v)
        shift=d.fit_offset(v.values())
        for tag,offset in ((arm,0.),(arm+'_offset',shift)):
            labels[tag]=d.right_ids(vp,test[arm],offset)
            dev[tag]=dict(offset=offset,**d.metrics(vp,test[arm],offset,base))
    for a in ('activation','restored'):
        dev[a]=d.metrics(vp,test[a],0.,base)
        labels[a]=d.right_ids(vp,test[a],0.)
    for a in DEV:
        retain=hits(stay[a])
        keep[a]=dict(correct=len(retain),lost_original=sorted(original_correct-retain),
                     lost_grid=sorted(grid_correct-retain))
    comparisons={}
    for tag,x in {**unedited,**dev}.items():
        if tag in ('integer','integer_offset','restored'):continue
        delta={k:dev['integer'][k]-x[k] for k in KEYS}
        comparisons[tag]=dict(delta,win=min(delta.values())>0)
    for a in DEV:
        if a not in ('integer','restored'):
            detail=signed.compare_pairs(vp,labels['integer'],labels[a])
            require(detail['local_edge']==comparisons[a]['win'],'paired score mismatch')
            comparisons[a]['counts']=detail
    calibrated=all(comparisons[k]['win'] for k in ('lora','lora_offset'))
    positive=train['lora']['bce']<.35 and train['lora']['ordered']>=22
    no_drop=not keep['integer']['lost_original'] and not keep['integer']['lost_grid']
    no_drop=no_drop and all(min(comparisons[k][key] for key in KEYS)>=0 for k in BASELINE)
    return dict(fit=train,validation=dev,retention=keep,versus=comparisons,
                quantization=compare(reference,test['qbase']),
                equivalent=compare(test['integer'],test['activation']),
                equivalent_keep=compare(stay['integer'],stay['activation']),
                fitted=positive,edge=calibrated,over_fit=positive and calibrated,
                no_drop=no_drop,over_all=calibrated and positive and no_drop and
                all(x['win'] for x in comparisons.values()))

def summary(groups):
    require(set(groups)==set(d.GROUPS),'mandatory roster')
    eligible=[v for g,v in groups.items() if g.startswith('binding-')]
    require(len(eligible)==3,'wrong scope')
    protected=all(v['no_drop'] for v in eligible)
    return dict(groups=groups,development=True,blind=False,promotion=False,
                useful_binding=protected and sum(v['over_fit'] for v in eligible)>=2,
                broader_binding=protected and sum(v['over_all'] for v in eligible)>=2)

def compute(root,control,integer,earlier):
    old=d.decode((earlier/'verdict.json').read_text())
    pairs=d.index_manifest(d.decode((control/'manifest.json').read_text()))
    orig=d.index_logits(d.read_lines(control/'results.jsonl'),pairs,'val')
    gold,stay=signed.index_retention(d.read_lines(integer/'retention.jsonl'))
    output={}
    for g in d.GROUPS:
        f=root/g
        rows=list(d.read_lines(f/'results.jsonl'))
        require(all(r.get('split') in ('keep','val') for r in rows),'unknown split')
        def ids(s):return {k for line in pairs[g,s] for k in line}
        fit=bucket(d.read_lines(f/'fits.jsonl'),g,'fit',TRAIN,ids('fit'))
        dev=bucket((r for r in rows if r['split']=='val'),g,'val',DEV,ids('val'))
        keep=bucket((r for r in rows if r['split']=='keep'),g,'keep',DEV,set(gold))
        output[g]=evaluate(g,pairs,fit,dev,keep,gold,stay[g,'q16'],orig[g,'q16',None],old['groups'][g])
    return summary(output)
if __name__=='__main__':
    print(json.dumps(compute(*map(Path,sys.argv[1:5])),indent=2,allow_nan=False))
