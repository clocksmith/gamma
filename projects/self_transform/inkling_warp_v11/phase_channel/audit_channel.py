"""Replay deterministic paths. Aggregate the movement test independently of the trainer."""
from pathlib import Path
import json,sys
from fractions import Fraction
from statistics import median

from reference import inspect,need,NAMES
from check_bound import certify

def read(p):
    def unique(items):
        x=dict(items)
        need(len(x)==len(items),'duplicate')
        return x
    return json.loads(Path(p).read_bytes(),object_pairs_hook=unique)

def score(real):
    g=read('limits.json')['binary']
    fixed=certify(g)
    need(fixed==196865817,'observations')
    first=read('frozen.json')
    rec=read('trial.json')
    need(0<rec['rss']<6*2**30 and 0<rec['seconds']<3600 and
         set(first)==set(rec['outcomes'])=={'16','64'},'training limits')
    inspect(rec)
    if real:
        from learn import generated,learn,grade
        t=generated('fit')
        held=[generated(s) for s in ('center','broad')]
    value={}
    winner=None
    info={}
    for h in ['16','64']:
        secs=0
        costs=value[h]={}
        info[h]={}
        need(set(rec['outcomes'][h])==set(first[h])==set(NAMES),'roster')
        for name in NAMES:
            row=rec['outcomes'][h][name]
            need({k:v for k,v in row.items() if k!='held'}==first[h][name],'checkpoint before holdout')
            if real:
                mirror=learn(name,int(h),t)
                for k in ['taps','trace','best']:need(row[k]==mirror[k],'trained coefficients')
            need(len(row['held'])==2 and all(0<=x<=142*128 for x in row['trace']),'trace')
            projections=[]
            timings=[]
            for p,j in enumerate(row['held']):
                need(all(0<=x<=142 for x in j['counts']),'cost')
                if real:
                    y=grade(name,int(h),row,held[p])
                    for k in ('counts','tests','total'):need(j[k]==y[k],'recomputed path')
                raw=Fraction(sum(j['counts']),2048*142)
                out=raw*g['positions']+133*8*4080
                projections.append(-(-out.numerator//out.denominator))
                seconds=[sum(v) for v in j['timers']]
                need(len(seconds)==3 and min(seconds)>0,'timings')
                timings.append(median(seconds))
            elapsed=max(timings)*15*g['positions']/(2048*142)
            secs+=elapsed
            cap=max(projections)
            pair=dict(projected=cap,passes=cap*20*g['unit']<=19*g['lower'])
            info[h][name]=dict(projected=projections,seconds=elapsed,
                              fit=min(row['trace']),leading=row['best'],parameters=row['taps'])
            costs[name]=pair
        if winner is None:
            chosen=min(('phase','coupled'),key=lambda k:costs[k]['projected'])
            if costs[chosen]['passes']:winner=[h,chosen]
        need(abs(rec['decision']['seconds'][h]-secs)<1e-6,'time mismatch')
    decision=rec['decision']
    need(value==decision['cost'] and winner==decision['selected'],'decision mismatch')
    speed=winner is not None and decision['seconds'][winner[0]]>14400
    need(speed==bool(decision['needs_speed']),'speed gate')
    return dict(rows=info,winner=winner,requires_speed=speed,meets_modelled_movement_limit=winner is not None)

if __name__=='__main__':
    need(sys.argv[1:] in ([],['--retrain']),'arguments')
    print(json.dumps(score(len(sys.argv)>1),indent=2))
