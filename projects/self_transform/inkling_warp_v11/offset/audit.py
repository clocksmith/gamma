"""Replay every optimizer objective without PyTorch. Cross-check the serialized artifacts."""
import math,hashlib,json,struct
from pathlib import Path
from collections import Counter
from score import read_lines,decode,fit_intercept
from qualify import evidence

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def softplus(x):
    return max(0.,x)+math.log1p(math.exp(-abs(x)))
def sigmoid(x):
    return math.exp(-softplus(-x))
def ordered(rows,ms):
    pos={r['pair']:m for r,m in zip(rows,ms,strict=True) if r['gold']=='YES'}
    neg={r['pair']:m for r,m in zip(rows,ms,strict=True) if r['gold']=='NO'}
    assert len(rows)==8 and len(pos)==4 and neg.keys()==pos.keys()
    return [(pos[j],neg[j]) for j in pos]
def near(x,y,tol=1e-10):
    assert math.isclose(x,y,abs_tol=tol,rel_tol=tol),(x,y)
def main():
    training=decode(Path('../../inkling_warp_v10/train.json').read_text())
    previous=Path('../revisit')
    trigger=evidence(training,list(read_lines(previous/'fits.jsonl')),read_lines(previous/'trace.jsonl'))
    assert trigger['eligible']
    other=decode(Path('gate.json').read_text())
    assert trigger['inputs']==other['inputs'] and other['eligible']
    for k in ['total','common']:near(trigger[k],other[k])
    analysis=decode(Path('../attribution/values.json').read_text())['changes']['three']
    assert analysis['majority']
    near(trigger['total'],analysis['change']['loss'])
    near(trigger['common'],analysis['change']['shared'])
    log=list(read_lines(Path('trace.jsonl')))
    high=max(r['rss_kib'] for r in log)
    assert log[0]['event']=='loaded' and log[0]['threads']==6
    it=iter(log[1:])
    def get(label,**keys):
        r=next(it)
        assert r['event']==label and all(r[k]==v for k,v in keys.items()),(label,keys)
        if 'seconds' in r:assert 0<r['seconds']<5400
        return r
    manifest=decode(Path('params/sha.json').read_text())
    fit={(r['id'],r['arm'],r['step']):r['margin'] for r in read_lines(Path('fits.jsonl'))}
    assert len(fit)==144
    times=Counter()
    valtime=Counter()
    overhead=Counter()
    checks={}
    arms=('profile','paired')
    max_grad={a:0. for a in arms}
    for j,(t,rows) in enumerate(training.items()):
        checks[t]={}
        for arm in (arms[::-1] if j%2 else arms):
            start=get('init',task=t,arm=arm)
            assert start['sha']==trigger['inputs'][t]['sha']
            spans=[]
            for step in range(25):
                r=get('update',task=t,arm=arm,step=step)
                ms=r['margins']
                assert all(math.isfinite(m) for m in ms)
                if step in (0,3):
                    assert all(fit[item['id'],arm,step]==m for item,m in zip(rows,ms,strict=True))
                if step==0:
                    assert all(trigger['inputs'][t]['scores'][item['id']]==m for item,m in zip(rows,ms,strict=True))
                pairs=ordered(rows,ms)
                b=fit_intercept(ms) if arm=='profile' else 0.
                near(r['offset'],b)
                if arm=='profile':
                    obj=math.fsum(softplus(-p-b)+softplus(n+b) for p,n in pairs)/8
                    gs=[(sigmoid(n+b)-sigmoid(-p-b))/8 for p,n in pairs]
                else:
                    obj=math.fsum(softplus((n-p)/2) for p,n in pairs)/4
                    gs=[0.]*4
                near(r['loss'],obj)
                near(r['total_grad'],abs(math.fsum(gs)),1.e-7)
                near(r['largest_pair_grad'],max(map(abs,gs)),1.e-7)
                assert r['total_grad']<=1e-6 and (arm=='profile' or r['largest_pair_grad']<=1e-6)
                assert r['optimizer_bytes']==516120 and len(r['grads'])==3
                assert all(math.isfinite(v) and v>=0 for pair in r['grads'].values() for v in pair)
                assert 0<r['objective_seconds']<r['seconds']
                max_grad[arm]=max(r['total_grad'],max_grad[arm])
                overhead[arm]+=r['objective_seconds']
                spans.append(r['seconds'])
            endpoint=get('fitted',task=t,arm=arm)
            path=Path('params')/f'{t}-{arm}.f32'
            assert sha(path)==manifest[t][arm]==endpoint['sha']
            assert path.stat().st_size==258048 and endpoint['bytes']==258048
            assert all(math.isfinite(x) for x, in struct.iter_unpack('<f',path.read_bytes()))
            pairs=ordered(rows,[fit[item['id'],arm,25] for item in rows])
            near(math.fsum(softplus(-p)+softplus(n) for p,n in pairs)/8,endpoint['loss'])
            assert sum(spans)+endpoint['final_seconds']<=endpoint['seconds']
            times[arm]+=endpoint['seconds']
            checks[t][arm]=dict(train_s=endpoint['seconds'],median_step_s=sorted(spans)[12],
                                 final_forward_s=endpoint['final_seconds'],blocks=len(spans))
    saved=get('sealed')
    assert saved['manifest']==sha(Path('params/sha.json'))
    for t in [*training,'intake+appeal']:
        for arm in arms:valtime[arm]+=get('validation',task=t,arm=arm)['seconds']
    done=get('done')
    assert next(it,None) is None and done['seconds']>saved['seconds']
    return dict(wall_s=done['seconds'],sealed_s=saved['seconds'],fit_s=times,validation_s=valtime,
                objective_s=overhead,peak_kib=high,max_abs_score_gradient_sum=max_grad,details=checks)

if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=2))
