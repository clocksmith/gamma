"""Independent decision, gradient and local routing checks."""
from pathlib import Path
from collections import Counter
from statistics import median
import hashlib,json,math,sys
import score_duel as judge
from q17_score import by_id
G='binding-S2'
def need(ok,msg):
    if not ok:raise ValueError(msg)
def read(p):return judge.decode(Path(p).read_text())
def lines(p):return list(judge.read_lines(Path(p)))

def local(rows,fit):
    names=('query_init','query_final','split_init','split_final')
    out={}
    for use in (1,2,3):
        blocks=[r for r in rows if r['use']==use]
        need([r['batch'] for r in blocks]==list(range(len(blocks))) and
             Counter(v for r in blocks for v in r['ids'])==Counter(fit),'training split')
        for r in blocks:
            need(set(r['arms'])==set(names),'local conditions')
            need(len({b['before'] for b in r['arms'].values()})==1,'starting clamp')
        for tag in names:
            obs=[r['arms'][tag] for r in blocks]
            sums=Counter()
            dist=[]
            for block,z in zip(blocks,obs,strict=True):
                need(len(z['tv'])==z['heads']==len(block['ids'])*24 and
                     all(0<=x<=1+1e-12 for x in z['tv']),'distribution')
                need(z['before']+z['entered']-z['exited']==z['after'] and
                     z['before']+z['entered']<=z['heads'] and z['after']>=z['entered'],'crossings')
                need(z['radial_ss']+z['derivative_ss']<=z['raw_ss']*(1+1e-10)
                     and z['actual_ss']<=z['raw_ss']*(1+1e-10),'projection contraction')
                for k,x in z.items():
                    if k!='tv':
                        need(math.isfinite(x) and x>=0,'energy')
                        sums[k]+=x
                dist.extend(z['tv'])
            n=sums['heads']
            need(n==1152 and sums['raw_ss']>0,'sample count')
            summary=dict(use=use,**dict(sums),variation=median(dist),tv_mean=sum(dist)/n,switched=sums['winner_changes']/n,
                         radial=sums['radial_ss']/sums['raw_ss'],differential=sums['derivative_ss']/sums['raw_ss'],
                         finite=sums['actual_ss']/sums['raw_ss'],net=(sums['after']-sums['before'])/n)
            summary['strong']=summary['net']>=.1 and summary['radial']>=.25 and summary['variation']>=.10
            out.setdefault(tag,[]).append(summary)
    return out

def compare(folder,query,duel):
    prior=read(query/(G+'.receipt.json'))
    need(not prior['site_pass'] and prior['group']==G,'trigger')
    manifest=judge.index_manifest(read(duel/'manifest.json'))
    tr,val=manifest[G,'fit'],manifest[G,'val']
    train_ids=[k for p in tr for k in p]
    eval_ids=[k for p in val for k in p]
    retain={r['id']:r['gold'] for r in read(duel/'retain.json' if (duel/'retain.json').exists() else duel.parent/'signed'/'retain.json')}
    need(len(retain)==16,'retention')
    trace=lines(folder/'trace.jsonl')
    event=lambda k:[r for r in trace if r['event']==k]
    need(event('start')[0]['roots']==event('complete')[0]['roots'],'backup state')
    need(event('parity')[0]['max_margin']<=1e-5,'cached score mismatch')
    base_trace=lines(query/(G+'.trace.jsonl'))
    need(next(e for e in base_trace if e['event']=='train')['init_sha']==event('matched')[0]['query_initial'],'query initial factors')
    need(next(e for e in base_trace if e['event']=='basis')['scores']==event('basis')[0]['scores'],'unaltered inputs')
    sites=event('svd')[0]['initial']
    need([sites[s]['rank'] for s in ('query17','output17','output23')]==[2,2,4] and
         abs(sum(v['movement']**2 for v in sites.values())-.0002)<1e-7 and all(v['slope']<0 for v in sites.values()),'allocation')
    need(len(event('basis')[0]['derivatives'])==7,'derivative count')
    steps=event('update')
    need([r['step'] for r in steps]==list(range(25)),'steps')
    for r in steps:
        need(len(r['scores'])==48 and math.isfinite(r['loss']) and
             math.isclose(r['lr'],.0025*(1+math.cos(math.pi*r['step']/25)),abs_tol=1e-14),'training trace')
    weights=(folder/'joint.f32').read_bytes()
    need(len(weights)==172032 and hashlib.sha256(weights).hexdigest()==event('locked')[0]['sha']==event('fit')[0]['sha'],'endpoint')
    fit=lines(folder/'fit.jsonl')
    need(len(fit)==96 and all(r['group']==G for r in fit),'fit length')
    trained=judge.metrics(tr,by_id([r for r in fit if r['step']==25],train_ids))
    need(math.isclose(trained['bce'],event('fit')[0]['loss'],abs_tol=1e-10),'fitting loss')
    rows=lines(folder/'eval.jsonl')
    arms=('base','joint','drop_query','drop_output','recurrent_only')
    need(Counter(r['arm'] for r in rows)==Counter({a:48 for a in arms}) and
         [r['arm'] for r in event('eval')]==list(arms),'outcomes')
    scores={a:by_id([r for r in rows if r['arm']==a],eval_ids+list(retain)) for a in arms}
    base=by_id([r for r in lines(query/G/'eval.jsonl') if r['arm']=='base'],eval_ids+list(retain))
    need(scores['base']==base,'prior logits')
    known=judge.right_ids(val,base,0.)
    vals={k:judge.metrics(val,v,reference=known) for k,v in scores.items()}
    external={k:prior['decisions'][k] for k in [*judge.controls(G),'svd_lora','plain_lora','query']}
    right=lambda v:{k for k,g in retain.items() if (v[k]>0)==(g=='YES')}
    retained={k:dict(correct=len(right(v)),broken=sorted(right(base)-right(v))) for k,v in scores.items()}
    fit_ok=trained['bce']<.35 and trained['ordered']>=22
    joint=vals['joint']
    advantage=all(joint['complete_pairs']-external[k]['complete_pairs']>=3 and
                  joint['ordered']-external[k]['ordered']>=2 for k in ('svd_lora','plain_lora','query'))
    necessary=all(joint['complete_pairs']-vals[k]['complete_pairs']>=2 for k in ('drop_query','drop_output'))
    competitive=all(joint['complete_pairs']>v['complete_pairs'] and joint['correct']>v['correct'] for v in external.values())
    split=fit_ok and advantage and necessary
    diag=local(lines(folder/'local.jsonl'),train_ids)
    return dict(cohort=G,adapter_sha=event('locked')[0]['sha'],training=trained,external=external,validation=vals,
                retention=retained,fit_pass=fit_ok,split_pass=split,
                competitive=split and competitive and not retained['joint']['broken'],local=diag,
                strong_clamp=all(r['strong'] for r in diag['query_init']),wall_s=event('complete')[0]['seconds'],
                train_s=event('fit')[0]['seconds'],peak_kib=max(r['rss_kib'] for r in trace))

if __name__=='__main__':
    print(json.dumps(compare(*map(Path,sys.argv[1:])),sort_keys=True,indent=2,allow_nan=False))
