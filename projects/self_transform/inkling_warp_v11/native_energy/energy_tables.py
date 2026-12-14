"""Display all sites with controls and no cross-group pooling."""
import math,json
from pathlib import Path
from count_again import read,ARMS,SOURCES,names

def table(head,rows):
    def line(r):print('| '+' | '.join(map(str,r))+' |')
    line(head)
    line(['---']+['---:']*(len(head)-1))
    for r in rows:line(r)
    print()

def ratio(a,b):
    if not b:return '—'
    return f'{100*a/b:.6f}%'

def main():
    body=read('verdict.json')
    root=Path('measured')
    env=read(root/'environment.json')
    print('# Numerical cost of keeping the inverse in binary16\n')
    print('Every intervention uses the original factors and a single authoritative projection. Squared cost uses units of 2⁻⁴⁸. Norm columns divide physical Euclidean error by the unrounded update norm. The first norm measures distance from the normally rounded result. The second measures error against the exact target accumulated in binary64. Each row maximum is an absolute norm in weight units. All timing columns report one-thread medians per projection, including preflight, writing and checks, in milliseconds.\n')
    print('**External** stores the missing origin data in a side stream. **Straight** uses binary choices on fixed pairs. **Pairs** and **phase** minimize word count on fixed and arbitrary pairings respectively. **Single** minimizes word count with no histogram. **Exchange** and **disjoint** rank by physical cost on all pairings and fixed pairs respectively. **Bit** uses the physical cost of single flips with no histogram. The denominator is all 42 matrices across three separate groups.\n')
    def by_site(ident,z,v):
        a=z['arms']
        def field(k,key):
            return a[k].get(key,'rejected')
        def cost(k):
            return f"{a[k]['cost']:,}" if 'cost' in a[k] else 'rejected'
        return [f'[{ident}](measured/{ident}.json)',z['rank'],z['packed'],
                *[cost(k) for k in ['straight','phase','disjoint','exchange','bit']],
                f"[{v.get('sharp',0)}/{v.get('rows',0)}](measured/{ident}.jsonl.gz)",v.get('strict',0)]
    def metrics(name,k,d):
        if d['exact']!=name['sites']:return [k,d['exact']]+['—']*8
        rival=name['comparisons'][k]
        return [k,d['exact'],f"{d['cells']:,}",f"{d['square']:,}",
                ratio(math.sqrt(d['square']*2.**-48),math.sqrt(name['reference'])),
                ratio(d['error'],1),f"{math.sqrt(d['peak']*2.**-48):.4g}",f"{d['install']:.1f}",f"{d['undo']:.1f}",
                '/'.join(str(rival[p]) for p in ('wins','ties','losses'))]
    for name,title in [('query','Published query projections'),('public','Published output projections'),('trained','Independently fitted output projections')]:
        g=body['groups'][name]
        c=g['classes']
        rows=[(id,read(root/(id+'.json'))) for key,id in names() if key==name]
        print(f"## {title}\n")
        print(f"The {g['sites']} matrices need {g['bytes']:,} bytes for the external recovery index, packing across rows within each matrix. A win means the new exchange code perturbs the particular matrix less than the method in that row. A tie means equal squared cost.\n")
        table(['Method','Restored','Words','Squared cost','Disturbance','Update error','Peak row','Install ms','Undo ms','W/T/L'],
              [metrics(g,k,g['methods'][k]) for k in ARMS])
        print(f"On {c.get('sharp',0):,} of {c.get('rows',0):,} ambiguous rows the exact worst-case cost on free positions equaled the lower bound allowing every position. On {c.get('strict',0):,} rows it beat even the lower bound for a disjoint matching on all positions. These are full-class counts, distinct from the actual disturbances above.\n")
        table(['Source','Rank','Index B','Straight','Phase','Disjoint','Exchange','Bit','Sharp','Strict'],
              [by_site(i,z,body['sites'][i]) for i,z in rows])
        for title,k in [('Deployment','returned'),('Physical objective','objective'),('Choice of partners','flexibility'),('Sharpness','sharp')]:
            print(f"{title} {'passed' if g['tests'][k] else 'failed'}.",end=' ' if k!='sharp' else '')
        print('\n')
    print('## Resource ledger\n')
    print(f"The measured run used {env['wall_s']:.2f} seconds including {env['acquisition_s']:.2f} seconds for pinned data acquisition. The process high-water mark was {env['rss']:,} bytes on {env['platform']}. Every live matrix uses 14,155,776 bytes. Original decoded factors beside it cost 4 × rank × 5,376 bytes. The source alphabet is 17,408 bytes. The largest 64-row tile has 196,608 entries, with 1,572,864 bytes per binary64 array. The row lists, product work, integer counts, proofs, audit copies of tiles, verification, temporary serialization, CPU checkpoint conversion and environment have additional costs. No reversal reads an input matrix from storage. All recovery methods use unchanged factors. Reported timings exclude data acquisition and independent proof construction.")
if __name__=='__main__':main()
