"""Decision counts for CS01. No import from any training or weight runtime."""
import json,sys,math
from pathlib import Path
import score_duel as d
import score_signed as w
from score_duel import require

SHAPES=('translation','coupling','placebo')
SITE=('fixed_one','rank_four')
FITTED=SHAPES+SITE
DEPLOYED=FITTED+('q16','replay','equivalent')
ADAPTERS=SITE+d.ADAPTERS

def parse(g,split,rows,wanted):
    arms=FITTED if split=='fit' else DEPLOYED
    scores={a:{} for a in arms}
    for row in rows:
        require(set(row)=={'group','split','id','margin','arm'},'bad fields')
        require(row['group']==g and row['split']==split,'wrong group or split')
        arm,x,uid=row['arm'],row['margin'],row['id']
        require(arm in arms and uid in wanted and uid not in scores[arm],'bad record or duplicate')
        require(type(x) in (int,float) and math.isfinite(x),'invalid logit')
        scores[arm][uid]=x
    require(all(xs.keys()==wanted for xs in scores.values()),'incomplete group')
    if split!='fit':
        require(scores['q16']==scores['replay'],'base predictions changed')
        for uid in wanted:
            x,y=scores['translation'][uid],scores['equivalent'][uid]
            require((x>0)==(y>0) and abs(x-y)<.001,'inequivalent rank one')
    return scores

def ids(xs):
    return {uid for pair in xs for uid in pair}

def outcomes(g,blocks,pairs,fits,validation,extra,keep_gold,keep,training,new):
    training=parse(g,'fit',training,ids(pairs[g,'fit']))
    require(all(row.get('split') in ('val','keep') for row in new),'bad evaluation split')
    val=parse(g,'val',(row for row in new if row['split']=='val'),ids(pairs[g,'val']))
    stay=parse(g,'keep',(row for row in new if row['split']=='keep'),set(keep_gold))
    require(stay['q16']==keep[g,'q16'] and val['q16']==validation[g,'q16',None],'control replay')
    require(keep_gold==blocks,'different retention targets')
    original=w.score_group(g,pairs,fits,validation,extra,keep_gold,keep)
    right={}; vp=pairs[g,'val']
    def rights(a,scores,b):
        right[a]=d.right_ids(vp,scores,b)
    for a in (*d.ADAPTERS,*d.controls(g)):
        rights(a,validation[g,a,None],0.)
    for a in (*d.ADAPTERS,'q16'):
        rights(a+'_offset',validation[g,a,None],original['validation'][a+'_offset']['offset'])
    for a in w.WALSH:rights(a,extra[g,a,'val'],0.)
    for a in FITTED:
        f=d.metrics(pairs[g,'fit'],training[a])
        offset=d.fit_offset(training[a].values())
        original['fit'][a]=f
        for name,b in ((a,0.),(a+'_offset',offset)):
            rights(name,val[a],b)
            original['validation'][name]={'offset':b,**d.metrics(vp,val[a],b,right['q16'])}
        original['qualification'][a]=d.qualify(f,original['validation'][a],original['benchmarks'])
        def hits(arm):
            return {i for i,s in stay[arm].items() if (s>0)==(keep_gold[i]=='YES')}
        diff=w.compare_items(hits(a),hits('q16'))
        original['retention'][a]=dict(correct=len(hits(a)),breaks=diff['losses'],**diff)

    def allcuts(arms):
        return [tag for a in arms for tag in (a,a+'_offset')]
    good=[a for a in (*d.ADAPTERS,'rank_four') if original['qualification'][a]['training_pass']]
    compare={}
    for a in SHAPES:
        other=allcuts([b for b in SHAPES if b!=a])
        baselines=d.controls(g)+('q16_offset',)
        ref=allcuts(ADAPTERS)
        scores={b:w.compare_pairs(vp,right[a],right[b]) for b in (*ref,*other,*baselines,*w.WALSH)}
        def beats(names):
            return all(scores[b]['local_edge'] for b in names)
        over=beats(ref)
        checks=dict(all_adapters=over,any_fitted_rank_four=bool(good),
                    passes_fit=original['qualification'][a]['training_pass'],
                    other_shapes=beats(other),other_controls=beats(baselines),
                    retained=original['retention'][a]['breaks']==0)
        compare[a]=dict(checks=checks,versus=scores,local_edge=over,
                        over_fitted_adapter_set=over and bool(good),
                        strict_coupling=(a=='coupling' and all(checks.values())),
                        signed_alternatives=beats(w.WALSH))
    original.update(fitted_rank_four=good,comparisons=compare,
                    equivalent_max_val=max(abs(val['translation'][i]-val['equivalent'][i]) for i in val['q16']),
                    equivalent_max_keep=max(abs(stay['translation'][i]-stay['equivalent'][i]) for i in stay['q16']))
    return original

def calculate(root,control,signed,manifest,retention):
    pairs=d.index_manifest(manifest)
    fit=d.index_logits(d.read_lines(control/'fits.jsonl'),pairs,'fit')
    val=d.index_logits(d.read_lines(control/'results.jsonl'),pairs,'val')
    extra=w.index_extras(d.read_lines(signed/'predictions.jsonl'),pairs)
    gold,keep=w.index_retention(d.read_lines(signed/'retention.jsonl'))
    targets={r['id']:r['gold'] for r in retention}
    require(len(retention)==len(targets)==16,'expected sixteen retention controls')
    results={}
    for g in d.GROUPS:
        folder=root/g
        results[g]=outcomes(g,targets,pairs,fit,val,extra,gold,keep,
                            d.read_lines(folder/'fit.jsonl'),list(d.read_lines(folder/'results.jsonl')))
    return dict(scope='public development only',blind_locked=True,promotion=False,groups=results)

if __name__=='__main__':
    folders=map(Path,sys.argv[1:4])
    source=d.decode(Path(sys.argv[4]).read_text())
    keep=d.decode(Path(sys.argv[5]).read_text())
    print(json.dumps(calculate(*folders,source,keep),indent=2,allow_nan=False))
