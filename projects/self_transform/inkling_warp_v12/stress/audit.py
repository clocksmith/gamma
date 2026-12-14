"""Reconcile raw counters using the standard library. See run.sh for a full rerun."""
from itertools import product
from pathlib import Path
import json

d=json.loads(Path('trials.json').read_bytes())
def need(value):
    if not value:raise ValueError('invalid result')
t=d['trials']
key=lambda x: (x['mode'],x['site'],x['sign'],x['member'])
need([key(x) for x in t]==list(product([2,3],[11,17,23],[-1,1],range(2))))
need(d['patterns']==32768 and d['tiny']=={'23':dict(total=26624,nonzero=26622),'16':dict(total=28416,nonzero=28414)})
for x in t:
    need(set(x['each'])==set(d['ops']) and x['stack'][3]==x['stack'][6] and x['stack'][5]==x['stack'][7])
    need(len(set(x['stack']))==6 and x['noncommuting']>0 and x['centers']==223)
    need(x['worst'][:3]==[1,26623,1] and x['worst_max']>=x['worst_min']>131072)
    need(x['hidden']>0 and x['peel_rejections']>0)
    for a,b,c,e,f,h in x['each'].values():
        need(0<=c<=min(26624,a) and b>=0 and a+b==32768 and a>=e>=0 and 0<=f<=a and len(bytes.fromhex(h))==32)
    need(all(x['each'][k][0]==32768 for k in ('A','B','C','wave','plus','minus')))
need(len(d['writers'])==8 and len(d['boundaries'])==2)
for x in d['writers']:
    need(x['rejected']==['limit','DEJ','DE','ED'] and x['addresses']['AB']!=x['addresses']['BA'])
for x in d['boundaries']:
    need(x['accepted']+x['refused']==x['probes']==5376 and x['ties']>0)
    need(all(a!=b and u==v for a,b,u,v in x['unsafe']))
print('# Frozen instructions at the three measured partner magnitudes\n')
print('Pooled over both signs, both positions in the pair and two code assignments. The crossings column counts changes of sign bit among accepted varying coordinates with a nonzero remainder. Tiny includes both zeros and requires magnitude below 2⁻²³.\n')
print('| Instruction | Reversed | Refused | Tiny reversed | Crossings | Accepted negative half ties |')
print('|---|---:|---:|---:|---:|---:|')
for name in ['A','B','C','plus','minus','wave','phase','limit','reverse','lower','upper','D','E','J','worst']:
    rows=[x['worst'] if name=='worst' else x['each'][name] for x in t]
    print('|',name,'|',' | '.join(f'{sum(a):,}' for a in list(zip(*rows))[:5]),'|')
print('\nThe last row uses only tiny sources and chooses coefficients per input. Its test is range refusal and preservation, not injectivity across different maps.\n')
print('| Complete checks | Count |')
print('|---|---:|')
for pretty,n in [('ABC to BC and final return',len(t)*32768),('AB different from BA',sum(x['noncommuting'] for x in t)),
                 ('Rejected intermediate overflow with representable final state',sum(x['hidden'] for x in t)),
                 ('Rejected removal after a legal install',sum(x['peel_rejections'] for x in t)),
                 ('Three-matrix transitions refused without modifying the menu or data',sum(len(x['rejected']) for x in d['writers'])),
                 ('Boundary probes',sum(x['probes'] for x in d['boundaries']))]:
    print(f'| {pretty} | {n:,} |')
