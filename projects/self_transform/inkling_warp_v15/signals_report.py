"""Offline ceiling, ranking and register transfer from the two forward-only screens."""
import json
import math
from statistics import fmean,pstdev
import sys
from concepts import examples,CASES
from recount import RAW,base,logits,require


def load(label,n):
    rows=list(map(json.loads,(RAW/(label+'.jsonl')).read_text().splitlines()))
    def match(event,**kwargs):
        return [x for x in rows if x['event']==event and all(x.get(k)==v for k,v in kwargs.items())]
    def one(event,**kwargs):
        x,=match(event,**kwargs)
        return x
    require(rows[-1]['event']=='complete' and one('open')['model']==base and
            one('runtime')['threads']==6 and rows[-1]['peak_kib']<52*2**20,'scope')
    restored=match('restored')
    require(len(restored)==n and all(x['sha']==logits and x['model']==base for x in restored),'undo')
    return one


def cue(name):
    one=load(name,1)
    require(one('trace',kind='repeat')['digest']==one('trace',kind='examples')['digest'],'prompt')
    for kind in ('plain','examples','cycle','repeat'):
        require(one('trace',kind=kind)['shapes']==[[16,48,n] for n in (3072,1024,1024)],'taps')
    print('# Shared output-direction ceiling\n')
    print('Percent of second-half squared response. Oracle columns use that half. '
          'Half uses a principal direction from the first eight inputs. Free amplitude per position and visit.\n')
    print('| Contrast | Projection | Per-site oracle | Shared oracle | Half | Saved edit | Walsh | Random |')
    print('|---|---|---:|---:|---:|---:|---:|---:|')
    keys=['site_ceiling','ceiling','half','packet','walsh','random']
    for c in ('prompt','mismatch','pairing'):
        data=[one('bound',comparison=c,family=f) for f in 'QKV']
        for f,x in zip(['Q','K','V','pooled'],data+[{k:sum(q[k] for q in data) for k in keys+['den']}]):
            t=[100*x[k]/x['den'] for k in keys]
            require(100.000001>=t[0]+1.e-8>=t[1] and t[1]+1.e-8>=max(t[2:]) and min(t)>=0,'bound')
            print(f'| {c} | {f} | '+' | '.join(f'{v:.4f}' for v in t)+' |')
    print(f"\nRepeated prompt trace identical. Wall {one('complete')['seconds']:.1f} s.")


def auc(v,y):
    a=[q for q,t in zip(v,y,strict=True) if t]
    b=[q for q,t in zip(v,y,strict=True) if not t]
    return fmean(float(p>n)+.5*float(p==n) for p in a for n in b)


def register(name):
    one=load(name,2)
    require(one('reference')['logits']==one('repeat')['logits'],'repeat')
    labels=list(examples())
    require(len({x[-1] for x in labels})==256,'examples')
    print('# Fixed vocabulary directions across recurrence\n')
    print('| Probe | Pair | Mean A AUROC | Mean B AUROC | A and not B, three draws |')
    print('|---|---|---:|---:|---|')
    for table in ('lm_head.weight','model.embed_tokens.weight'):
        combined=[]
        for k,(policy,*_) in enumerate(CASES):
            sub=labels[64*k:64*k+64]
            a,b=[x[1] for x in sub],[x[2] for x in sub]
            goal=[u and not v for u,v in zip(a,b)]
            require(sum(goal)==16,'balance')
            outcomes=[]
            for d in range(3):
                x,y=one('read',table=table,policy=k,draw=d)['signals']
                require(0<max(x['words'],y['words'])<=32,'format')
                p,q=x['values'],y['values']
                outcomes.append((auc(p,a),auc(q,b),auc([u-v for u,v in zip(p,q,strict=True)],goal)))
            u,v,w=zip(*outcomes)
            combined.extend(w)
            print(f'| {table} | {policy} | {fmean(u):.4f} | {fmean(v):.4f} | '+', '.join(f'{z:.4f}' for z in w)+' |')
        print(f'| {table} | All | | | {fmean(combined):.4f} |')
    print('\nCoherent odd response divided by the population standard deviation before writing.\n')
    print('| Write | Read | Slot | Signal | Background | Ratio |')
    print('|---|---|---:|---:|---:|---:|')
    for w,r in [('lexical','same'),('random','same'),('random','lexical')]:
        for s in (10,41,47):
            x=one('contrast',arm=w,reader=r,slot=s)
            require(len(x['signal'])==len(x['background'])==256,'count')
            a=abs(fmean(x['signal']))
            b=pstdev(x['background'])
            require(b>0 and math.isfinite(a/b),'variance')
            print(f'| {w} | {r} | {s} | {a:.7f} | {b:.7f} | {a/b:.5f} |')
    print(f"\nUnmodified repeat identical. Wall {one('complete')['seconds']:.1f} s.")


if __name__=='__main__':
    {'cue':cue,'register':register}[sys.argv[1]](sys.argv[2])
