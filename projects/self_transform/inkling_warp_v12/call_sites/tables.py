"""Public receipt tables for all 360 site spectra, with no intervention selection."""
from pathlib import Path
from statistics import median
import json

def table(columns,rows):
    print()
    print('| '+' | '.join(columns)+' |')
    print('|'+'|'.join(['---']+['---:']*(len(columns)-1))+'|')
    for row in rows:print('| '+' | '.join(str(x) for x in row)+' |')

v=json.loads(Path(__file__).with_name('verdict.json').read_bytes())
runs=v['states']
order=('base','r4','r32')
names=('q_proj','k_proj','v_proj','o_proj','mlp.gate')
print('# Attention lengths and gradient spectra at 24 layers')
print()
print('The [measurement plan](PLAN.md) uses the same 256 fitting requests at three frozen states. '
      'There are %s singular values across %d matrices. No new parameters were fitted.'%(format(v['singular_values'],','),v['matrices']))
print()
print('## How often the query and key limits changed a vector')
print()
print('A hit means the actual multiplier was below one. Vectors shorter than the limit of about 22.63 retain their length. '
      'Each of 48 block calls has 24 query heads and eight distinct key heads. The three populations overlap.')
table(['Weights','Population','Heads','Hits','Exposures','Hit rate','Mean length','Maximum'],
      ([k,p,t,r['hits'],r['n'],f"{r['rate']:.4%}",f"{r['mean']:.3f}",f"{r['maximum']:.3f}"] for k in order
       for p in ('nodes','prompt','predictions') for t in ('q','k') for r in (runs[k]['caps'][p][t],)))
print('\nNodes count distinct prefix positions per batch. Prompt positions count repetitions. Prediction positions include stop. '
      'The last prompt position participates in the last two populations.')
print('\n## Medians across 24 layers')
print('\nEnergy is the share of squared singular values. The 90% and 99% columns give the smallest numbers of directions that reach those fractions. '
      'Each layer has one vote. A zero gradient has no direction fraction and is excluded from the medians.')
def med(rows,name):
    vals=[float(x[name]) if name.startswith('d') else float(x['captured'][name]) for x in rows]
    if not vals:return 'undefined'
    return format(median(vals),'.1f' if name.startswith('d') else '.3%')
columns=['4','32','d90','d99']
summary=[]
for k in order:
    for site in names:
        rows=[r for r in runs[k]['matrices'] if r['site']==site and r['d90'] is not None]
        summary.append([k,site,len(rows)]+[med(rows,n) for n in columns])
table(['Weights','Projection','Layers used','Top 4','Top 32','90%','99%'],summary)
print('\n## Individual layers')
print('\nEach cell gives top-four energy, top-32 energy and the 90% dimension, in that order. '
      'The reported gradients include every use of shared parameters. The expert gate derivative holds the selected experts fixed.')
def display(x):
    if x['d90'] is None:return 'undefined'
    return f"{x['captured']['4']:.1%} / {x['captured']['32']:.1%} / {x['d90']}"
for k in order:
    print(f'\n### {k}')
    print(f'\n[All singular values]({k}.csv.gz) and [per-head, per-visit length records]({k}.json)')
    q={(r['layer'],r['site']):r for r in runs[k]['matrices']}
    table(['Layer',*names],([i]+[display(q[i,site]) for site in names] for i in range(24)))
print('\nThe [full recount](verdict.json) gives every matrix norm and energy fraction at ranks 1, 2, 4, 8, 16 and 32. '
      'Run `bash verify.sh` here to check it without a checkpoint. Only matched generations can establish an accuracy difference.')
