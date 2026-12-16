"""Service and preparation are different quantities. Keep unlike charges visible."""
from contextlib import redirect_stdout
from io import StringIO
from fractions import Fraction
from math import floor,ceil
import sys
from warm_report import ARMS, RAW, ST14, load, read, report


def only(rows,event,arm=None):
    r,=[r for r in rows if r['event']==event and (arm is None or r.get('arm')==arm)]
    return r


def interval(info,name):
    q=Fraction(19,20)
    info={k:(Fraction(str(c)),Fraction(str(m))) for k,(c,m) in info.items()}
    # Every cost is one intercept and one slope per whole batch.
    lo,hi=1,None
    c,m=info[name]
    for rival,(b,d) in info.items():
        if rival==name:continue
        a=m-q*d
        h=q*b-c
        if a>0:hi=floor(h/a) if hi is None else min(hi,floor(h/a))
        elif a<0:lo=max(lo,ceil(h/a))
        elif h<0:return None
    if hi is not None and hi<lo:return None
    return lo,hi


def show(bounds):
    if bounds is None:return 'none'
    lo,hi=bounds
    if hi is None:return f'from {lo}'
    if lo==hi:return str(lo)
    return f'{lo} to {hi}'


def training(device):
    fit=load(ST14/'receipts/fits.jsonl')
    r=load(ST14/'receipts/direct.jsonl')
    f=load(RAW/'breadth01.jsonl')
    v=load(RAW/'visits01.jsonl')
    assert only(fit,'packet','rank1')['digest']==only(r,'start','rank1')['parent']
    assert only(r,'selected','rank1')['packet']==only(v,'plan')['packet']==only(device,'setup')['packet']
    assert only(f,'selected','attention1')['packet']==only(device,'parts')['fresh']
    def seconds(rows,arm):
        steps=[x for x in rows if x.get('arm')==arm and x['event']=='update']
        assert [x['step'] for x in steps]==list(range(1,17))
        return sum(x['seconds'] for x in steps)
    updates={'fresh':seconds(f,'attention1'),'timed':seconds(r,'rank1'),'shots':0.}
    searches={'fresh':only(f,'complete')['seconds'],'timed':only(v,'complete')['seconds']+updates['timed'],'shots':0.}
    return updates,searches


def price(label):
    assert not label.endswith('check')
    with redirect_stdout(StringIO()):report(label)
    events=load(RAW/label/'events.jsonl')
    programs=list(ARMS)
    costs=training(events)
    print('# What is paid once, and what repeats?\n')
    print('| Method | Prepare and save s | One snapshot B | 16 CPU updates s | With named search s | Warm 16 s | Per request s |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    slopes,setup={},{}
    for a in programs:
        p=only(events,'prefix',a)
        setup[a]=(p['ms']+p['save'])/1000
        served=[r for r in events if r['event']=='serve' and r['arm']==a]
        assert len(served)==32 and all(r['wall']>0 for r in served)
        slopes[a]=sum(r['wall'] for r in served)/2000
        print(f"| {a} | {setup[a]:.2f} | {p['size']+p['meta']:,} | {costs[0][a]:.2f} | {costs[1][a]:.2f} | {slopes[a]:.2f} | {slopes[a]/16:.3f} |")
    if any(read(RAW/f'{label}_{a}.score.json')['totals']['pass_native']!=16 for a in programs):
        print('\nDifferent success rates. No matched time comparison.')
        return
    print('\nNumber of full batches with at least 5% lower modeled time than **each** alternative. Descriptive arithmetic only.\n')
    print('| One-time components charged | Timed | Fresh | Examples |')
    print('|---|---:|---:|---:|')
    zero=dict.fromkeys(programs,0.)
    for title,cache,training_bill in [
        ('Already warm',zero,zero),('Build cache',setup,zero),('Build cache and pay updates',setup,costs[0]),
        ('Build cache and pay named search',setup,costs[1])]:
        info={a:(cache[a]+training_bill[a],slopes[a]) for a in programs}
        print('| '+title+' | '+' | '.join(show(interval(info,a)) for a in programs)+' |')
    print('\nOne batch repeats all 16 requests. This projection assumes equal prices for serial CPU and GPU seconds. '
          'It omits some development costs. Search charges are different historical experiments.')


if __name__=='__main__':
    price(sys.argv[1])
