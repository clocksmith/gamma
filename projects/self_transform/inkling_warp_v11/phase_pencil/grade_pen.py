"""Scalar recount with the independent integer root checker."""
import math,json
from pathlib import Path
from itertools import combinations
from second import agree,verify

R=Path('results')
SITES=(11,17,23)
PAIRS=list(combinations(range(1,10),2))


def read(p):return json.loads(Path(p).read_bytes())
def same(a,b):return math.isclose(a,b,rel_tol=1.e-9,abs_tol=1.e-12)
def norm_error(sumerr):return math.sqrt(max(0,sumerr/6.))


def input_check(s,j,g):
    prior=read(f'../phase_path/measured/{s}/{j:02d}.json')
    proof=read(f'../peft_live/spectra/{j:02d}.json')
    val=proof['singular'][f'model.layers.{s}.self_attn.o_proj.linear.weight']
    amp=math.fsum(y*y for y in val)
    verify(amp>0 and same(amp,g['norm']**2) and same(amp,prior['ss']) and 0<=g['gap']<1.e-8)
    verify(g['site']==s==prior['site'] and g['index']==j==prior['index'] and
           proof['file_sha']==g['public']==prior['public'] and g['factor']==prior['factor_sha'])
    p=prior['arms']['free']
    verify(p['packet_bytes']==21760 and same(p['relative']**2,p['apply']['sse']/amp))
    return [x*x/amp for x in val],p['trace']['sse'][-1]/amp,p['relative']**2
def sample(g,sa,sb):
    s,d=sa[0],sb[0]
    verify(same(sum(sorted(s+d,reverse=True)[:16]),g['split']))
    verify(same(sum(s[:16])+sum(d[:16]),g['rank']))
    u=min(g['left'],g['right'],g['rank'])
    verify(0<=g['split']<=u+1.e-9<=2+2.e-9 and same(u,g['upper']))
    gap=max(abs(g['left']-g['gram_left']),abs(g['right']-g['gram_right']))
    verify(gap<1.e-9)
    hist=g['histories']
    verify(len(hist)==2 and all(len(h)==13 and all(v+1.e-11>=w for w,v in zip(h,h[1:])) for h in hist))
    k=int(hist[1][-1]>hist[0][-1])
    verify(k==g['pick'] and same(hist[k][-1],g['energy']) and 0<=g['energy']<=u+1.e-9 and
           len(g['errors'])==2 and same(sum(g['errors'])+g['energy'],2))
    verify(0<=g['q_sse']<=.5*(16/2**28)**2 and len(g['polynomial'])==17 and 0<g['seconds']<3600)
    planes=agree(g['polynomial'],g['roots'])
    for r in [g['rotation'],g['real']]:
        if 'errors' in r:
            verify(len(r['errors'])==2 and all(math.isfinite(y) and y>=0 for y in r['errors']) and
                   (max(r['errors'])<1.e-8)==r['ok'] and r['condition']>=1-1.e-11)
        else:verify(not r['ok'] and 'reason' in r)
    return dict(min_sse=max(0,2-u),fit_sse=sum(g['errors']),separate_sse=max(0,2-g['split']),
         reference_sse=sa[1]+sb[1],grid_sse=sa[2]+sb[2],planes=planes,gap=gap,
         rotation=g['rotation']['ok'],real=g['real']['ok'],coupled=bool(planes and g['rotation']['ok']))


def grade():
    meta=read(R/'summary.json')
    verify(0<meta['acquisition_s']<meta['seconds']<3600 and 0<meta['peak']<6*2**30)
    rows={pair:[] for pair in PAIRS}
    for site in SITES:
        x=read(R/f'{site}.json')
        verify(x['site']==site and len(x['checks'])==9 and len(x['rows'])==36)
        single=[input_check(site,j,q) for j,q in enumerate(x['checks'],start=1)]
        for g,(a,b) in zip(x['rows'],PAIRS,strict=True):
            verify((g['a'],g['b'])==(a,b))
            rows[a,b].append(sample(g,single[a-1],single[b-1]))
    combined=[]
    for (a,b),pts in rows.items():
        total={k[:-4]:norm_error(sum(p[k] for p in pts)) for k in pts[0] if k.endswith('_sse')}
        total['prospect']=total['min']<=.99*min(total['separate'],total['reference'])
        total['near']=min(abs(total['min']-.99*total[k]) for k in ('separate','reference'))<1.e-7
        total['certified_sites']=sum(p['coupled'] for p in pts)
        combined.append(dict(a=a,b=b,sites=pts,**total))
    raw=sum(rows.values(),[])
    count=sum(x['certified_sites']>=2 for x in combined)
    return dict(pass_function=count>=27,function_pairs=count,pass_reach=all(p['prospect'] for p in combined),
         potential_pairs=sum(p['prospect'] for p in combined),close_calls=sum(p['near'] for p in combined),
         resolved=sum(p['planes'] is not None for p in raw),pencils_with_nonreal=sum(bool(p['planes']) for p in raw),
         spectral_check=max(p['gap'] for p in raw),fits=sum(p['rotation'] for p in raw),
         real_fits=sum(p['real'] for p in raw),pairs=combined)


if __name__=='__main__':print(json.dumps(grade(),sort_keys=True,indent=2,allow_nan=False))
