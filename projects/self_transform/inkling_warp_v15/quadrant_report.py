"""Recount projection energies before computing ratios. Stdlib only."""
from pathlib import Path
import json
import math


def require(ok):
    if not ok:
        raise ValueError('invalid projection receipt')


def main():
    rows=[json.loads(l) for l in (Path(__file__).parent/'receipts/quadrant01/events.jsonl').read_text().splitlines()]
    require(rows[-1]['event']=='complete' and rows[-1]['count']==72 and
            rows[-1]['peak_kib']<52*2**20 and rows[-1]['seconds']<1800)
    opened,=[q for q in rows if q['event']=='open']
    require([q['arm'] for q in rows if q['event']=='restored' and q['sha']==opened['logits']
             and q['model']==opened['model']]==['qkv','basis'])
    capture,=[q for q in rows if q['event']=='capture']
    sites=[q for q in rows if q['event']=='site']
    require([q['site'] for q in sites]==[i for i in range(96) if i%4<3])
    require(capture['bytes']==sum(q['inputs']*2304*4 for q in sites))
    for q in sites:
        d=q['data']
        for k in ('neighbor','random','principal'):
            for value in ('base','change','union'):
                require(0<=d[k][value]<=d['total'][value]*1.000001)
            require(d[k]['rounded']<=d[k]['change'])
    def tab(fam):
        sel=[q['data'] for q in sites if fam=='all' or 'QKV'[q['site']%4]==fam]
        def energy(k,j):
            return math.fsum(q[k][j] for q in sel)
        def pct(k,j,ref):
            return 100*energy(k,j)/energy('total',ref)
        scores={}
        for k in ('neighbor','random','principal'):
            scores[k]=[pct(k,j,i) for j,i in [('base','base'),('change','change'),('rounded','change'),('union','union')]]
            print(f'| {fam} | {k} | '+' | '.join(f'{x:.6f}' for x in scores[k])+' |')
        p=pct('total','shared','change')
        r=pct('total','shared_response','union')
        print(f'| {fam} | original factors | — | — | {p:.6f} | {r:.6f} |')
        return scores

    print("""# Energy in a checkpoint-derived basis

All numbers are percentages pooled over the relevant tensors before division. The final column for the three bases is an upper bound with arbitrary per-input scores. For the original factors it is the actual fraction of squared output error removed relative to zero. The original factors also use an actual reconstruction for movement.

| Sites | Source | Base | Movement | Rounded movement | Response |
|---|---|---:|---:|---:|---:|""")
    for label in 'QKV':
        tab(label)
    s=tab('all')
    _,a,b,c=s['neighbor']
    tests=[a>=10,a-s['random'][1]>=5,c>=25,a-b<=1]
    print('\nEligibility for this neighboring basis — '+' / '.join('pass' if i else 'fail' for i in tests)+
          ' (movement, lead over random, output span, rounding).')
    print(f"\nElapsed time was {rows[-1]['seconds']:.2f} s. Peak process RSS was {rows[-1]['peak_kib']:,} KiB. "
          f"Sampled inputs occupied {capture['bytes']:,} bytes. The reference copy for subtraction took 1,132,462,080 bytes.")


if __name__=='__main__':
    main()
