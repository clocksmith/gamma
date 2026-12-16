"""A retrospective readout of local interventions. Never fit a controller on a failed oracle."""
from collections import defaultdict
import math
import random
from statistics import fmean
from pathlib import Path
import json
import sys
from recount import RAW,base,logits,require


def load(name):
    rows=list(map(json.loads,(RAW/(name+'.jsonl')).read_text().splitlines()))
    body=[q for q in rows if q['event']=='contrast']
    require(len(body)==64 and rows[0]['threads']==6 and rows[-1]['event']=='complete','scope')
    require(rows[-1]['peak_kib']<52*2**20 and rows[-1]['seconds']<2700,'budget')
    opened,=[q for q in rows if q['event']=='open']
    restored,=[q for q in rows if q['event']=='restored']
    for q in (opened,restored):
        require(q['model']==base and q.get('logits',q.get('sha'))==logits,'recovery')
    repeat,=[q for q in rows if q['event']=='repeat']
    require(repeat['logits']==body[0]['logits'] and repeat['sensor']==body[0]['sensor'],'repeat')
    neutral=[q for q in rows if q['event']=='neutral']
    require(len(neutral)==5 and all(q['delta']<=.05 and not q['top'] for q in neutral),'roundoff')
    plan,=[q for q in rows if q['event']=='plan']
    require(plan['packet']=='5f8055c51b638e437744f0643d39cf519daa5fbb3ab1842e754e2818c0c9e197','packet')
    data=defaultdict(list)
    for i,q in enumerate(body):
        require((q['panel'],q['lang'],q['case'])==(('reference','new')[i//32],'HJ'[i%2],i//2%16),'pairing')
        require(0<q['cut']<q['n']<=96 and len(q['sensor'])==q['n'] and q['nodes']<=900,'size')
        for j,(route,word,la,lb,a,b) in enumerate(zip(q['sensor'],q['last'],*q['loss'],*q['hit'],strict=True)):
            require(len(set(route))==8 and min(route)>=0 and max(route)<128,'routing')
            require(min(la,lb)>=0 and math.isfinite(la+lb) and {a,b}<={0,1},'score')
            data[q['panel']].append(dict(route=route,word=word,lang=q['lang'],case=q['case'],index=j,
                                         phase=int(j>=q['cut']),loss=(la,lb),hit=(a,b),gain=la-lb))
    return data,rows[-1],max(q['delta'] for q in neutral)


def score(xs,mask):
    gain=n=a=on=off=0
    for q,m in zip(xs,mask,strict=True):
        gain+=q['loss'][m]
        n+=m
        a+=q['hit'][m]
        on+=q['hit'][m]>q['hit'][0]
        off+=q['hit'][m]<q['hit'][0]
    return [n,gain/len(xs),a,on,off]


def readout(ref,tests,features):
    scores=defaultdict(float)
    counts=defaultdict(int)
    for q in ref:
        for k in features(q):
            scores[k]+=max(-1,min(1,q['gain']))
            counts[k]+=1
    def points(k):
        return round(127*scores[k]/(counts[k]+2))
    return [sum(points(k) for k in features(x))>0 for x in tests]


def evaluate(d):
    ref,xs=d['reference'],d['new']
    rules={'Off':lambda q:False,'On':lambda q:True,'Name of language':lambda q:q['lang']=='H',
           'Declaration':lambda q:q['phase']==0,'First token':lambda q:q['index']==0,
           'Language and declaration':lambda q:q['lang']=='H' and q['phase']==0,
           'Language and first token':lambda q:q['lang']=='H' and q['index']==0}
    controls={k:[f(q) for q in xs] for k,f in rules.items()}
    hard=[q['hit'][1]>q['hit'][0] for q in xs]
    soft=[q['gain']>0 for q in xs]
    table={k:score(xs,v) for k,v in controls.items()}
    room=score(xs,hard)[2]-max(row[2] for row in table.values())
    gap=min(row[1] for row in table.values())-score(xs,soft)[1]
    if room/len(xs)>=.02 and gap>=.02:
        controls['Previous token']=readout(ref,xs,lambda q:[q['word']])
        controls['Language, phase, token']=readout(ref,xs,lambda q:[(q['lang'],q['phase'],q['word'])])
        controls['Prelude experts']=readout(ref,xs,lambda q:q['route'])
        controls['Experts and language']=readout(ref,xs,lambda q:[(q['lang'],e) for e in q['route']])
    print('\n| One-step rule | On | NLL | Correct | Rescues | Losses |')
    print('|---|---:|---:|---:|---:|---:|')
    for k,v in controls.items():
        n,l,h,a,b=score(xs,v)
        print(f'| {k} | {n} | {l:.5f} | {h} | {a} | {b} |')
    for k,v in [('Oracle for hits',hard),('Oracle for NLL',soft)]:
        n,l,h,a,b=score(xs,v)
        print(f'| {k} | {n} | {l:.5f} | {h} | {a} | {b} |')
    print(f'\nAgainst the strongest fixed rule per column, even perfect foresight adds '
          f'{room}/{len(xs)} ({100*room/len(xs):.3f} points) or saves {gap:.5f} nats per token.')
    if 'Prelude experts' in controls:
        plain=[score(xs,v) for k,v in controls.items() if 'expert' not in k.lower()]
        for k in ('Prelude experts','Experts and language'):
            v=controls[k]
            n,l,h,*_=score(xs,v)
            rng=random.Random(151921)
            rand=[]
            for _ in range(100):
                m=v.copy()
                rng.shuffle(m)
                rand.append(score(xs,m))
            print(f'\n{k} against strongest plain rule per column '
                  f'{h-max(p[2] for p in plain):+d} hits, {min(p[1] for p in plain)-l:+.5f} nats saved. '
                  f'Random at {n} activations averages {fmean(p[2] for p in rand):.2f} hits '
                  f'and {fmean(p[1] for p in rand):.5f} nats.')
    else:
        print('\nStop before estimating any predictor from the reference pairs.')
    print('\n| Scope | Tokens | Off hits | On hits | Rescues | Losses | NLL saved |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for lang in 'HJ':
        for phase,group in enumerate(['declaration','body']):
            subset=[q for q in xs if q['lang']==lang and q['phase']==phase]
            _,f,b,*_=score(subset,[False]*len(subset))
            _,g,t,a,r=score(subset,[True]*len(subset))
            print(f'| {lang} {group} | {len(subset)} | {b} | {t} | {a} | {r} | {f-g:+.5f} |')


def report(label):
    data,wall,delta=load(label)
    print('# Local counterfactuals on 16 new Hemlock and JavaScript pairs\n')
    print('Same fixed base history on both sides. A hit matches one canonical next token. '
          'Oracle rows use the answer. Lower NLL is better. These are diagnostic targets.')
    evaluate(data)
    print(f"\nRepeated logits and routes matched. Neutral twin maximum logit gap {delta:.6g}. "
          f"Wall {wall['seconds']:.1f} s. Peak {wall['peak_kib']/2**20:.2f} GiB.")


if __name__=='__main__':
    report(sys.argv[1])
