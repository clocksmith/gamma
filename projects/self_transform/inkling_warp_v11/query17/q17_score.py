"""Recount scores and check every update and ledger; no model or training code required."""
import hashlib, json,math,sys,struct
from pathlib import Path
import score_duel as judge
from batches import GROUPS
from collections import Counter

Q17="712af4a25e7d034b0ee806ff2ed18409602cbf36a77f2b6235ced5e30725eedc"
O17="cee4f01dbf7c62633aa26a1784b45be273148e83dad9cb7e40e18bd04c5c537f"
O23="54c40975603b20ce5abf9e4cfe6c5dd18c0246018c1c2d813f76f28a52edc752"
def check_packet(packet):
    require(len(packet)==43104,'length')
    require(struct.unpack_from('<4sBBBBHHHHQQ',packet)==(b'Q801',1,22,17,23,3072,2304,0,4,0,43040),'header')
    domain=b'Q801 L17 queries L23 outputs with fixed Q16 L17 output'+bytes([0])+bytes.fromhex(Q17+O23+O17)
    require(hashlib.sha256(domain+packet[:-32]).digest()==packet[-32:],'digest')
    for off in (32,32+21520):
        require(min(struct.unpack_from('<4i',packet,off))>=0 and 128 not in packet[off+16:off+21520],'factors')


ARMS=('base','query','only_query','only_output','base3','query3','integer3','restored3')
def require(flag,msg):
    if not flag:raise ValueError(msg)
def read(p):return judge.decode(Path(p).read_text())
def lines(p):return list(judge.read_lines(Path(p)))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def by_id(rows,ids):
    vals={row['id']:row['margin'] for row in rows}
    require(set(vals)==set(ids) and len(rows)==len(vals) and all(
        type(v) in (float,int) and math.isfinite(v) and -60<=v<=60 for v in vals.values()),'margin coverage')
    return vals

def summarize(group,runs,ref,duel):
    require(group in GROUPS,'cohort')
    pairs=judge.index_manifest(read(duel/'manifest.json'))
    tr,val=pairs[group,'fit'],pairs[group,'val']
    fit_ids=[j for pair in tr for j in pair]
    ids=[j for pair in val for j in pair]
    keep={r['id']:r['gold'] for r in read(duel/'retain.json' if (duel/'retain.json').exists() else duel.parent/'signed'/'retain.json')}
    require(len(keep)==16,'retention')
    control=ref/group
    original=lines(control/'fits.jsonl')
    trigger=judge.metrics(tr,by_id([r for r in original if r['step']==25 and r['arm']=='svd_lora'],fit_ids))
    require(trigger['ordered']<22,'trigger')
    original_basis=next(x for x in lines(ref/(group+'.trace.jsonl')) if x['event']=='basis')
    root=runs/group
    fit=lines(root/'fit.jsonl')
    require(len(fit)==96 and all(r['group']==group and r['arm']=='svd_lora' for r in fit),'fit length')
    require(by_id([r for r in fit if r['step']==0],fit_ids)==by_id([r for r in original if r['step']==0 and r['arm']=='svd_lora'],fit_ids),'fit base')
    post=by_id([r for r in fit if r['step']==25],fit_ids)
    fitted=judge.metrics(tr,post)
    preds=lines(root/'eval.jsonl')
    require(Counter(r['arm'] for r in preds)==Counter({a:48 for a in ARMS}) and all(r['group']==group for r in preds),'evaluation roster')
    full={a:by_id([r for r in preds if r['arm']==a],ids+list(keep)) for a in ARMS}
    require(full['base3']==full['restored3'],'logits')
    def retention(a):
        correct=sorted(u for u,k in keep.items() if (full[a][u]>0)==(k=='YES'))
        return dict(correct=len(correct),misses=sorted(set(keep)-set(correct)))
    reference=judge.right_ids(val,full['base'],0.)
    saved=[r for r in lines(duel/'controls.jsonl') if r['group']==group]+[r for r in lines(control/'results.jsonl') if r['arm']!='q16']
    raw={name:by_id([r for r in saved if r['arm']==name],ids) for name in sorted(set(r['arm'] for r in saved))}
    require(set(raw)==set(judge.controls(group))|{'svd_lora','plain_lora'} and raw['q16']=={i:full['base'][i] for i in ids},'previous outcomes')
    outcomes={a:judge.metrics(val,x,reference=reference) for a,x in (raw|full).items()}
    def flips(a,b,keys):
        return sorted(i for i in keys if (full[a][i]>0)!=(full[b][i]>0))
    movement={a+'__'+b:dict(changed=flips(a,b,ids),retention=flips(a,b,keep),max_gap=max(abs(full[a][i]-full[b][i]) for i in full[a]))
              for a,b in [('base','base3'),('query','query3'),('query3','integer3'),('base3','restored3')]}
    trace=lines(runs/(group+'.trace.jsonl'))
    groups=iter(trace)
    def event(name,**values):
        rec=next(groups)
        require(rec['event']==name and all(rec[k]==v for k,v in values.items()),name)
        return rec
    event('loaded',threads=6)
    event('start',group=group,trigger=trigger['ordered'])
    parity=event('parity')
    require(parity['max_margin']<=1e-5 and max(parity['max_grad'])<1e-3,'prefix')
    layout=read(duel/'layout.json')[group]['fit']['blocks']
    for j,x in enumerate(layout):event('derivative',batch=j,n=x['n'],nodes=x['nodes'],tokens=x['tokens'])
    basis=event('basis',scores=original_basis['scores'])
    require(len(basis['derivatives'])==4 and min(basis['derivatives'])>0,'per-use gradient')
    for i in (17,23):
        svd=event('svd',layer=i)
        require(abs(svd['fraction']-.01)<1e-5 and svd['slope']<0 and 0<svd['gradient_energy']<=1.001,'direction')
    event('train',arm='svd_lora')
    fit_order=[x['id'] for x in read(duel/'panels.json')[group]['fit']]
    steps=[]
    for j in range(25):
        row=event('update',arm='svd_lora',step=j,optimizer_bytes=344080)
        require(row['lr']==.005*(1+math.cos(math.pi*j/25))/2,'optimizer')
        stats=judge.metrics(tr,dict(zip(fit_order,row['scores'],strict=True)))
        require(math.isclose(row['loss'],stats['bce'],rel_tol=1e-10) and row['ordered']==stats['ordered'],'step score')
        require(row['seconds']>0 and all(math.isfinite(x) and x>=0 for v in row['norms'].values() for x in v),'gradient')
        steps.append(row['seconds'])
    trained=root/'svd_lora.f32'
    fp=event('fit',arm='svd_lora',sha=digest(trained),bytes=172032,ordered=fitted['ordered'],correct=fitted['correct'],complete=fitted['complete_pairs'])
    require(trained.stat().st_size==172032 and all(math.isfinite(x) for x, in struct.iter_unpack('<f',trained.read_bytes())) and math.isclose(fitted['bce'],fp['loss'],rel_tol=1e-10),'fit')
    lock=event('locked',sha=fp['sha'])
    def test(arm):
        r=event('test',arm=arm)
        require(min(r['dev_s'],r['ret_s'])>0,'time')
        return [r['dev_s'],r['ret_s']]
    elapsed={a:test(a) for a in ARMS[:4]}
    ready=event('ready',both_codes=28311552,both_scales=21504,both_views=56623104)
    data=root/'Q801.bin'
    event('pack',sha=digest(data),bytes=43104)
    packet=data.read_bytes()
    check_packet(packet)
    require(ready['sha'][0]==[Q17,O23],'code identity')
    for a in ARMS[4:6]:elapsed[a]=test(a)
    install=event('install')
    elapsed[ARMS[6]]=test(ARMS[6])
    undo=event('inverse',sha=ready['sha'])
    for m in (install,undo):
        require(math.isclose(m['total_s'],m['change_s']+m['check_s']) and min(m['change_s'],m['check_s'])>0,'timing')
    require(all(i!=j for i,j in zip(install['sha'][0],undo['sha'][0],strict=True)),'inert install')
    require([c['changed'] for c in install['changed']]==[c['changed'] for c in undo['changed']],'undo')
    elapsed[ARMS[7]]=test(ARMS[7])
    end=event('done',group=group)
    require(next(groups,None) is None and sum(steps)<fp['seconds']<=lock['seconds']<end['seconds'],'events')
    q,o=outcomes['query'],outcomes['svd_lora']
    passed=fitted['bce']<.35 and fitted['ordered']>=22
    site=passed and q['complete_pairs']-o['complete_pairs']>=3 and q['ordered']-o['ordered']>=2
    query_test=site and q['complete_pairs']-outcomes['only_output']['complete_pairs']>=2
    return dict(group=group,output_fit=trigger,query_fit=fitted,fit_pass=passed,site_pass=site,query_pass=query_test,
                decisions=outcomes,retention={a:retention(a) for a in ARMS},comparisons=movement,
                prefix_bytes=basis['cache_bytes'],step_median_s=sorted(steps)[12],fit_s=fp['seconds'],
                peak_kib=max(row['rss_kib'] for row in trace),total_s=end['seconds'],test_s=elapsed,
                install=install,inverse=undo,ready=ready,adapter_sha=fp['sha'],packet_sha=digest(data))
if __name__=='__main__':
    print(json.dumps(summarize(sys.argv[1],*map(Path,sys.argv[2:])),allow_nan=False,indent=2,sort_keys=True))
