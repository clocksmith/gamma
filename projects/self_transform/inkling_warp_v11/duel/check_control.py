"""Mechanical check of one fresh Q16 replay and the full trace. No training decisions."""
import json,math,hashlib,struct,sys
from pathlib import Path
from batches import ARMS,GROUPS
from precision import Q16,FP16
from collect import merge,load

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def check(group,where):
    panels=json.loads(Path('panels.json').read_text())
    layout=json.loads(Path('layout.json').read_text())[group]
    fit=panels[group]['fit']
    post,dev=merge(group,where,load('controls.jsonl'))
    if len(post)!=192 or len(dev)!=64:raise ValueError('counts')
    root=where/group
    metadata=json.loads((root/'locked.json').read_text())
    trace=load(where/(group+'.trace.jsonl'))
    assert trace[0]['event']=='loaded' and trace[0]['threads']==6
    assert [r['sha'] for r in trace if r['event']=='fp16']==list(FP16)
    assert [r['sha'] for r in trace if r['event']=='q16']==list(Q16)
    it=iter(trace[5:])
    def event(e,**fields):
        r=next(it)
        assert e==r['event'] and all(r[k]==v for k,v in fields.items()),(r['event'],e)
        if 'seconds' in r:assert r['seconds']>0 and math.isfinite(r['seconds'])
        return r
    begin=event('begin',group=group)
    p=event('parity')
    assert p['max_margin']<=1.e-5
    for k,item in enumerate(layout['fit']['blocks']):
        event('derivative',batch=k,**{v:item[v] for v in ['nodes','tokens','n']})
    early=event('basis')
    assert len(early['scores'])==48 and early['cache_bytes']>0
    assert all(x>0 for x in early['derivatives']+early['gradient_norms'])
    start=early['seconds']
    init=[]
    for i in [17,23]:
        item=event('svd',layer=i)
        assert abs(item['fraction']-.01)<=1.e-5 and item['slope']<0 and 0<item['gradient_energy']<=1.001
        init.append(item['gradient_energy'])
        start+=item['seconds']
    details={}
    for arm in (ARMS if GROUPS.index(group)%2==0 else ARMS[::-1]):
        event('train',arm=arm)
        times=[]
        for j in range(25):
            r=event('update',arm=arm,step=j)
            assert r['lr']==(.005*(1+math.cos(math.pi*j/25))/2 if arm=='svd_lora' else .0005)
            assert len(r['scores'])==48 and all(math.isfinite(m) for m in r['scores'])
            for a,b in r['norms'].values():
                assert math.isfinite(a+b) and min(a,b)>=0
                if arm=='plain_lora' and j==0:assert a==0
            if j==0:
                if arm=='plain_lora':
                    assert r['scores']==early['scores']
                entry_loss=r['loss']
            terms=[x if item['gold']=='NO' else -x for x,item in zip(r['scores'],fit,strict=True)]
            loss=math.fsum(max(0,x)+math.log1p(math.exp(-abs(x))) for x in terms)/48
            assert math.isclose(loss,r['loss'],rel_tol=1e-12,abs_tol=1e-12)
            assert r['optimizer_bytes']==2*172032+16
            times.append(r['seconds'])
        end=event('fit',arm=arm)
        assert sum(times)+end['final_seconds']<=end['seconds']
        path=root/(arm+'.f32')
        assert sha(path)==end['sha']==metadata[arm]
        assert len(path.read_bytes())==end['bytes']==172032
        assert all(math.isfinite(v) for v, in struct.iter_unpack('<f',path.read_bytes()))
        details[arm]=dict(fit_s=end['seconds'],last_eval_s=end['final_seconds'],median_update_s=sorted(times)[12],
                          init_loss=entry_loss,fit_loss=end['loss'],bytes=end['bytes'],ordered=end['ordered'],
                          complete=end['complete'],correct=end['correct'],adam_bytes=r['optimizer_bytes'])
    lock=event('sealed',sha=sha(root/'locked.json'))
    cost={arm:event('evaluated',arm=arm,n=32)['seconds'] for arm in ('q16',*ARMS)}
    end=event('done',group=group,sha=begin['sha'])
    assert next(it,None) is None and lock['seconds']<end['seconds']
    return dict(group=group,peak_kib=max(x['rss_kib'] for x in trace),wall_s=end['seconds'],
                first_check_s=p['seconds'],shared_gradient_cache_and_svd_s=start,energy=init,
                cache_bytes=early['cache_bytes'],fold_diff=early['partial_batch_gap'],
                fold_changed=early['partial_batch_decision_changes'],validation_s=cost,arms=details)

if __name__=='__main__':
    print(json.dumps(check(sys.argv[1],Path('runs')),indent=2,allow_nan=False))
