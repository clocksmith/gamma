"""No training libraries. Inspect actual deployment, proof, cost and shared effort."""
from collections import defaultdict
from pathlib import Path
import hashlib,json,math,statistics

ALL=('four8','byte4','twist','free','continue','pair','phase','random','shear','general')
ROOT=Path('measurements')
LAYERS=(8,14,20)


def need(ok):
    if not ok:raise ValueError('measurement disagreement')


def same(a,b):return math.isclose(a,b,rel_tol=1.e-8,abs_tol=1.e-18)
def read(f):return json.loads(Path(f).read_bytes())
def hex64(h):return type(h)==str and len(h)==64 and bytes.fromhex(h).hex()==h
def geo(v):return math.exp(statistics.mean(math.log(x) for x in v))


def score(x,s,i,release,given,table):
    need(x['site']==s and x['index']==i and x['public']==release['file_sha'] and x['repo']==release['repo']
         and x['commit']==release['commit'] and x['initial']==x['grid'] and hex64(x['grid']) and hex64(x['factor']))
    name=f'model.layers.{s}.self_attn.o_proj.linear.weight'
    sing=release['singular'][name]
    need(x['raw']==given[name] and x['source_rank']==len(sing) and
         same(x['ss'],sum(v*v for v in sing)) and set(x['arms'])==set(ALL))
    if i in (3,4,5,8):
        old=read(f'../radius/measured/{s}/{i:02d}.json')
        need(x['factor']==old['factor_sha'] and x['initial']==old['initial'])
    seed=x['arms']['free']['training']
    rates=[p for p in seed['rates'] if p]
    need(0<sum(rates)<=32 and len(rates)<=28)
    for k,y in x['arms'].items():
        need(y['packet_bytes']==21760 and hex64(y['packet_sha']) and y['fit_s']>0)
        z=y['witness']
        f=y['apply']
        need(z['words']==7077888 and z['rows']==2304 and z['active']==f['sha']==y['repeat']['sha']!=x['initial'])
        need(y['undo']['sha']==y['back']['sha']==x['initial'] and hex64(f['sha']))
        need(z['changed']==f['changed'] and 0<f['changed']<=7077888 and 0<f['peak']<=32768 and
             0<=z['near_ties']<=z['words'] and 0<=z['nearest']<=z['sse']+1.e-16)
        need(same(z['sse'],f['sse']) and same(x['ss']*y['relative']**2,f['sse']) and
             same(y['svd_tail'],sum(h*h for h in sing[z['rank']:])) and
             z['continuous']>=y['svd_tail']-x['ss']*1.e-12)
        for part in ('apply','repeat','undo','back'):
            r=y[part]
            need(r['expanded_bytes']==z['rank']*5376*8 and
                 0<r['check_s']<r['total_s'] and 0<r['preflight_s']<r['total_s'])
        if k in ALL[:2]:
            need(z['rank']==(8 if k=='four8' else 4))
            if i in (3,4,5,8):
                need(y['apply']['sha']==old['arms'][k]['apply']['sha'])
            continue
        need(y['dependency']==table['twist' if k=='twist' else 'free'])
        detail=y['training']
        if k in ('twist','free'):
            seq=detail['sse']
            need(len(seq)==6 and len([r for r in detail['rates'] if r])==z['rank'])
        else:
            seq=detail['losses']
            n=len(rates)
            need(z['rank']==n and detail['rates']==rates and len(seq)==7 and same(seq[0],seed['sse'][-1]))
            need(detail['calls']==[36*rates.count(b) for b in range(1,7)])
            blocks=0 if k=='continue' else 6*(n//2)-detail['fallback']
            need(sum(detail['pair'])==blocks and sum(detail['one'])==2*(n*6-2*blocks))
            need(detail['checked']==(0 if k in ('continue','pair') else 2*blocks)
                 and 0<=detail['max_relative']<1.e-10)
        need(all(0<=b<=a*(1+1.e-9) for a,b in zip(seq,seq[1:])) and same(z['continuous'],seq[-1]))


def grade():
    info=read(ROOT/'resources.json')
    need(0<info['peak']<6*2**30 and 0<info['seconds']<10800)
    price={f:hashlib.sha256(Path(f'../phase_path/learned/{f}.bin').read_bytes()).hexdigest()
          for f in ('free','twist')}
    refs={u['key']:u['raw'] for u in read('../native_gauge/measured/projections.json')}
    total=[]
    groups=defaultdict(list)
    for i in range(1,10):
        source=read(f'../peft_live/spectra/{i:02d}.json')
        collected=[read(ROOT/str(s)/f'{i:02d}.json') for s in LAYERS]
        for s,x in zip(LAYERS,collected):
            score(x,s,i,source,refs,price)
        den=sum(z['ss'] for z in collected)
        loss={k:math.sqrt(sum(z['arms'][k]['apply']['sse'] for z in collected)/den) for k in ALL}
        actual={k:math.sqrt(sum(z['arms'][k]['witness']['continuous'] for z in collected)/den) for k in ALL}
        rival=min((k for k in ALL if k!='phase'),key=lambda k:loss[k])
        owner=source['repo'].split('/')[0]
        delta=loss['phase']/loss[rival]
        groups[owner].append(delta)
        total.append(dict(index=i,owner=owner,release=source['repo'],rival=rival,ratio=delta,relative=loss,
                          continuous=actual,winner=min(ALL,key=loss.get)))
    need(len(groups)==7 and sorted(map(len,groups.values()))==[1]*6+[3])
    by_owner={k:geo(rows) for k,rows in groups.items()}
    return dict(pass_useful=all(z<=.99 for z in by_owner.values()),pass_close=all(z<=1.01 for z in by_owner.values()),
            average_ratio=geo(by_owner.values()),by_owner=by_owner,results=total,
            measured_programs=len(total)*len(LAYERS)*len(ALL),round_trips=2*len(total)*len(LAYERS)*len(ALL))


if __name__=='__main__':print(json.dumps(grade(),sort_keys=True,indent=2,allow_nan=False))
