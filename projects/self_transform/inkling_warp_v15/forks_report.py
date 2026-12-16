"""Analyze switches in which the only permitted change is after the final cache write."""
from collections import Counter
from itertools import product
import json
import sys
from choice_report import fitted,SCHEMA,ARMS
from recount import RAW,base,logits,digest,require
from calls_report import INPUTS


PHASE='ANFB'
ARM=['base']+ARMS


def audit(label):
    logs=list(map(json.loads,(RAW/(label+'.jsonl')).read_bytes().splitlines()))
    require([x['event']for x in logs]==['runtime','loaded','open','validation']+['ranked']*18+['restored','complete'],'order')
    run,_,original,k=logs[:4]
    post,wall=logs[-2:]
    require(run['threads']==6 and run['device']=='cpu' and wall['seconds']<1500 and
            max(x.get('peak_kib',0)for x in logs)<52*2**20,'cost')
    require(k['arms']==ARM and k['schema']==SCHEMA and k['input']==INPUTS and
            k['selection']==digest(RAW.parent/'terminal.selection'),'assignment')
    require(original['model']==post['model']==base and original['logits']==post['sha']==logits,'checkpoint')
    f,q,w,_=fitted('choice01')
    ref=[r for r in f if r['split']=='validation']
    samples={}
    for r,x in zip(ref,logs[4:-2],strict=True):
        require(all(x[c]==r[c]for c in ['desk','index','positions','features','target']),'capture')
        for case in x['cases']:
            rid=case['case']
            require(rid not in samples and len(rid)==64,'repetition')
            samples[rid]=case['branches']
    rows=sum(samples.values(),[])
    require(len(samples)==64 and len(rows)==422 and
            Counter(r[0]for r in rows)=={'A':112,'N':114,'F':90,'B':106},'positions')
    require(Counter(r[1]for r in rows)=={'A':112,'N':114,'copy':143,'end':25,'bar':28},'kinds')
    for phase,y,n,*ranks in rows:
        require(len(ranks)==5 and n>1 and all(0<x<=n for x in ranks),'rank')
        require((phase==y if phase in 'AN' else y=='copy' if phase=='F' else y in ('copy','bar','end')),'stage')
    for i,event in enumerate([q]+w):
        require(sum(z[i+3]==1 for z in rows)==event['hits'] and
                sum(z[i+3]==1 and z[1]=='copy'for z in rows)==event['copy_hits'],'hits')
    return list(samples.values()),wall


def passing(cases,combo,k=1):
    return {i for i,rows in enumerate(cases) if all(x[3+combo[PHASE.index(x[0])]]<=k for x in rows)}


def analyze(cases,wall):
    print('# Which decisions lose the answer?\n')
    print('Validation, 64 reference paths. The 422 choices are measured with every earlier token supplied correctly.\n')
    print('| Program | Complete | First wrong action | Name | Copied token | Next field | End | Top two | Top four |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    exact=[]
    for i,m in enumerate(ARM):
        misses=Counter(next((r[1]for r in q if r[3+i]>1),'ok')for q in cases)
        stats=[misses[k]for k in ('ok','A','N','copy','bar','end')]
        exact.append(passing(cases,[i]*4))
        require(len(exact[-1])==stats[0] and sum(stats)==len(cases),'profile')
        print('|',m,'|',' | '.join(map(str,stats+[len(passing(cases,[i]*4,k))for k in [2,4]])),'|')
    print('\nTop two and four count whole paths with every required choice inside that many candidates. '
          'A fixed-width beam need not recover them.\n')
    print('| Program | Action errors /112 | Name errors /114 | Copy errors /143 | Next field /28 | End /25 |')
    print('|---|---:|---:|---:|---:|---:|')
    for i,m in enumerate(ARM):
        err=Counter(r[1] for q in cases for r in q if r[3+i]>1)
        print('|',m,'|',' | '.join(str(err[k]) for k in ('A','N','copy','bar','end')),'|')
    print('\n## Can turning the edit off at some stages help?\n')
    print('A selects the action, N selects and finishes names, F begins a value, B extends or closes it. '
          'All schedules were compared on this same validation set. Selection is optimistic.\n')
    print('| Program | Stages on | Correct | Gain over better standalone | Perfect selection per answer | Perfect selection per token |')
    print('|---|---|---:|---:|---:|---:|')
    keep=[]
    for i,m in enumerate(ARM[1:],1):
        score,opt=max((len(passing(cases,c)),c) for c in product([0,i],repeat=4))
        lift=score-max(len(exact[i]),len(exact[0]))
        stages=''.join(p for p,z in zip(PHASE,opt)if z) or 'none'
        bound=sum(all(min(r[3],r[3+i])==1 for r in q) for q in cases)
        print('|',m,'|',stages,'|',score,'|',lift,'|',len(exact[0]|exact[i]),'|',bound,'|')
        if score>=40 and lift>=5:keep.append((score,lift,-i,m,stages))
    print('\nEligible schedule:', ' '.join(max(keep)[3:]) if keep else 'none')
    best=max(len(passing(cases,c)) for c in product(range(5),repeat=4))
    print(f"\nWith all four packets, best fixed choice by stage {best}. "
          f"Perfect choice by request {len(set.union(*exact))}. "
          f"Perfect choice by token {sum(all(min(r[3:])==1 for r in q) for q in cases)}.")
    print(f"\nCapture and scoring {wall['seconds']:.2f} s. Peak RSS {wall['peak_kib']:,} KiB. "
          "Every reference activation hash and restored model and factual logit hash matched.")


if __name__=='__main__':
    analyze(*audit(sys.argv[1]))
