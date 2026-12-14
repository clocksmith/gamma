"""A scalar score decomposition. All decision labels stay out of fit."""
from __future__ import annotations
from pathlib import Path
import math,sys,json,itertools
from statistics import mean
from judge_service import require,read,unpack,key,winner,TASK

TAU=1.5
LETTERS=((-1,-1),(-1,1),(1,-1),(1,1))
IDENTITY='centered/1.5'


def triggers(decision):
    r=decision['arms']['float-joint']
    return dict(incomplete=len(decision['admitted'])!=2,weak=r['joint']['hit']<48,
                interfere=len(r['composition']['both_singles_lost'])>=4)


def contrasts(z):
    p,q,r,s=z
    return ((r+s-p-q)/4,(q+s-p-r)/4,(p+s-q-r)/4)


def reduce4(z):
    m=sum(z)/4
    return [v-m for v in z]


def plot(a,b,d):
    return [x*a+y*b+x*y*d for x,y in LETTERS]


def width(z):return max(z)-min(z)


def sign(c):return int(c>0)


def add(u,v):
    return [x+y for x,y in zip(u,v,strict=True)]


def minus(u,v):
    return [x-y for x,y in zip(u,v,strict=True)]


def target(z,task,y):
    require(task in TASK and y in (0,1),'one bit')
    return [val*.5+TAU*(2*y-1)*cs[TASK.index(task)] for val,cs in zip(reduce4(z),LETTERS,strict=True)]


def one(gold,o,x,y,z):
    a,b,d=contrasts(o)
    ax,bx,dx=contrasts(x)
    ay,by,dy=contrasts(y)
    h=minus(add(x,y),o)
    p,q,h3=contrasts(h)
    e=minus(z,h)
    top=winner(h)
    gap=h[top]-max(v for i,v in enumerate(h) if i!=top)
    stable=gap>width(e)
    u=minus(reduce4(x),target(o,"channel",gold//2))
    v=minus(reduce4(y),target(o,"state",gold%2))
    cost=width(u)+width(v)+width(e)
    ids=dict(letters=2*(winner(x)//2)+(winner(y)%2),bits=2*sign(ax)+sign(by),
             additive=top,without=winner(plot(p,q,0)),stack=winner(z))
    require(not stable or top==winner(z),'margin implication')
    require(not cost<2*TAU or winner(z)==gold,'joint implication')
    require(all(abs(a-b)<1e-10 for a,b in zip(plot(p,q,h3),reduce4(h))),'coordinate error')
    state=[abs(bx-b),abs(ay-a),abs(dx-d),abs(dy-d)]
    disagree=[(winner(x)//2==gold//2 and sign(ax)!=gold//2),
              (winner(y)%2==gold%2 and sign(by)!=gold%2)]
    return dict(gold=gold,decision=ids,spread=width(e),gap=gap,stable=stable,
                charged=cost,solved=cost<2*TAU,nuisance=state,hidden_error=disagree)


def summarize(rows):
    totals={k:sum(x['decision'][k]==x['gold'] for x in rows) for k in rows[0]['decision']}
    changes={}
    for a,b in [('letters','bits'),('bits','additive'),('letters','additive'),('additive','without'),
                ('without','stack'),('additive','stack'),('letters','stack')]:
        old={i for i,x in enumerate(rows) if x['decision'][a]==x['gold']}
        new={i for i,x in enumerate(rows) if x['decision'][b]==x['gold']}
        changes[a+'_'+b]=dict(gained=sorted(new-old),lost=sorted(old-new),
                          changed=sum(x['decision'][a]!=x['decision'][b] for x in rows))
    return dict(total=totals,transitions=changes,
        stable=sum(x['stable'] for x in rows),solved=sum(x['solved'] for x in rows),
        nuisance=[mean(x['nuisance'][i] for x in rows) for i in range(4)],
        hidden_error=[sum(x['hidden_error'][i] for x in rows) for i in range(2)],
        spread=mean(x['spread'] for x in rows),rows=rows)


def audit(assets,base,folder):
    roster=read(Path(assets)/'manifest12.json')['parts']
    original=read(Path(base)/'base.json')['dev']
    unpack(roster,original)
    answer={}
    for item in sorted(Path(folder).glob('*-joint.json')):
        kind=item.name.removesuffix('-joint.json')
        def data(arm):
            v=read(item.with_name(kind+'-'+arm+'.json'))['dev']
            unpack(roster,v)
            require(v['digest']==original['digest'],'prompt')
            return v['scores']
        x=data('channel')
        y=data('state')
        for label in ('joint','reverse'):
            if label=='reverse' and not item.with_name(kind+'-reverse.json').exists():continue
            observed=data(label)
            answer[kind+'-'+label]=summarize([one(r['gold'],h,a,b,j)
                for r,h,a,b,j in zip(roster['dev'],original['scores'],x,y,observed,strict=True)])
    return answer


if __name__=="__main__":print(json.dumps(audit(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
