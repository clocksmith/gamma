"""Check finite-field witnesses, score comparisons and residuals without the model runtime."""
import math,json,sys
from pathlib import Path
from minor_check import check,audit

GROUPS=('solo-S2','binding-S2','solo-S4','binding-S4','binding-S1')
ARMS=('translation','coupling','placebo')
BASE=['cee4f01dbf7c62633aa26a1784b45be273148e83dad9cb7e40e18bd04c5c537f',
      '54c40975603b20ce5abf9e4cfe6c5dd18c0246018c1c2d813f76f28a52edc752']
def sub(a,b):
    return [x-y for x,y in zip(a,b,strict=True)]

def same(x,y):
    if x is None or y is None:
        check(x is None and y is None,'undefined ratio')
    else:
        check(math.isclose(x,y,rel_tol=2e-9,abs_tol=2e-12),f'inconsistent scalar {x}, {y}')

def size(xs):return math.hypot(*xs)

def ratio(a,b):
    return size(a)/size(b) if size(b) else None

def disagree(a,b):
    return sum((x>0)!=(y>0) for x,y in zip(a,b,strict=True))

def clean(xs,n):
    check(len(xs)==n and all(math.isfinite(x) for x in xs),'missing score or nonfinite')

def values(a):
    y,f=a['hidden'],a['finite']
    s=y['values']
    clean(s,336)
    check(sorted(s,reverse=True)==s and min(s)>=0 and max(s)>0,'singular values')
    same(size(s),y['key_effect'])
    same(ratio(s[1:],s),y['best_one'])
    same(ratio(s[4:],s),y['best_four'])
    check(y['matched_hidden_error']+1e-10>=y['best_one'],'impossible rank-one error')
    z,v,b,x,r=y['linear'],y['achieved'],f['base'],f['actual'],f['rank_one']
    for seq in (z,v,b,x,r):clean(seq,48)
    same(ratio(sub(z,v),z),y['relative_error'])
    same(ratio(sub(x,r),sub(x,b)),f['relative_error'])
    same(ratio(sub(z,sub(x,b)),sub(x,b)),f['target_linearization'])
    same(ratio(sub(z,sub(r,b)),sub(x,b)),f['interpolant_linearization'])
    same(max(map(abs,sub(x,r))),f['max_abs'])
    check(disagree(x,r)==f['disagreed'] and disagree(x,b)==f['changed'] and
          disagree(r,b)==f['changed_adapter'],'different decisions')
    check(a['cached_error']<.001 and a['endpoint_error']<.001,'replay failed')

def validate(group,src):
    logs=[json.loads(line) for line in src.read_text().splitlines()]
    def one(tag):
        (r,)=[x for x in logs if x['event']==tag]
        return r
    j=one('evidence')
    last=one('finished')
    check(j['group']==group==last['group'] and one('loaded')['threads']==6,'runtime')
    check(j['baseline']==last['baseline']==BASE and j['compute']==last['compute'],'starting model')
    check(one('cache')['score_error']<.001,'cache')
    taps=[r for r in logs if r['event']=='capture']
    check(sum(v['n'] for v in taps)==48 and taps[0]['relative_gradient_error']<.001,'captures')
    rank=audit(j['certificate'],48,3072)
    p=j['profile']['values']
    clean(p,48)
    check(sorted(p,reverse=True)==p and p[-1]>=0,'response conditioning')
    numerical=sum(v>1e-12*p[0] for v in p)
    check(numerical==j['profile']['rank'],'truncation')
    arms=[r for r in logs if r['event']=='arm']
    check(tuple(v['arm'] for v in arms)==ARMS,'missing condition')
    result={}
    for a in arms:
        values(a)
        enter,exit=a['apply'],a['undo']
        check(not enter['undo'] and exit['undo'] and enter['mode']==a['arm']==exit['mode'],'mode')
        check(enter['codes'][0]==BASE[0] and enter['codes'][1]!=BASE[1],'edit')
        check(exit['codes']==BASE and exit['compute']==last['compute'],'inverse')
        check(a['seal']==enter['digest']==exit['digest'],'program')
        check(enter['crossed']==exit['crossed'],'asymmetric action')
        f,y=a['finite'],a['hidden']
        check(f['base']==one('cache')['base'],'different inputs')
        result[a['arm']]=dict(hidden_error=y['best_four'],match_one=y['best_one'],
                norm=y['norm_ratio'],first_order=y['relative_error'],finite=f['relative_error'],
                changed=f['changed'],disagreed=f['disagreed'],max_error=f['max_abs'])
    return dict(rank=rank,numerical=numerical,condition=p[0]/p[-1] if p[-1] else None,
                det=j['certificate']['determinant'],arms=result,seconds=last['seconds'])

def summarize(root):
    data={g:validate(g,root/(g+'.jsonl')) for g in GROUPS}
    return dict(gradient_model_only=True,validation=False,groups=data,
                full=all(d['rank']==48 for d in data.values()),
                high_hidden=all(d['arms']['coupling']['hidden_error']>=.1 for d in data.values()),
                numerical=all(d['numerical']==48 and all(
                    v['first_order'] is not None and v['first_order']<=1e-7
                    for v in d['arms'].values()) for d in data.values()))

if __name__=='__main__':
    print(json.dumps(summarize(Path(sys.argv[1])),indent=2,allow_nan=False))
