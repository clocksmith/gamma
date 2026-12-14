"""Deterministic table of exact means. Figures in millions rounded only for display."""
from pathlib import Path
import json

def tag(n):
    return ''.join(x for i,x in enumerate('ABCD') if n&(1<<i))

def mean(n):return f'{n/16e6:.5f}'

def show(d):
    print('# Keeping the representable center inside the three-word interval')
    print('\nA shift average is the sum of the minimum movement costs of all sixteen commands for each used block, divided by sixteen. It includes every required byte. The uniform-shift comparison does not say which particular message costs less. Each line uses the same 71,500,900-byte library, potentially different inverse indices, and exactly one allowed binary16 step per coordinate. Positive numbers indicate fewer modified words under the centered joint code.')
    print('\n## Change in movement, millions of binary16 words')
    print('\nThe product may choose a group law for each shape and state. The oracle may switch product laws for each starting point. Both can choose a different alignment for each active state. The floor also drops headers and recovery information, so a positive result there is stronger. Changed sites compares against a separate best product on only the matrices with a changed ordinary merge using the same centered layout. Unchanged sites gives the corresponding comparison elsewhere. Separate minima need not add to the joint minimum.')
    print('\n| Active | Best other layout, joint | Parity | Product, center | Product, all | Oracle | Floor | Changed sites | Unchanged sites |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for x in d['savings']:
        print('| '+tag(x['mask'])+' | '+' | '.join(mean(x[k]) for k in ('other','parity','center_product','product','oracle','universal','changed_only','unchanged_only'))+' |')
    print('\n## All observations')
    print('\nMovements refer to millions of words. Middle is the percentage of used blocks with four interior positions. Infeasible states have no movement columns.')
    for key,z in d['costs'].items():
        print('\n###',key.capitalize())
        print('\n| Active | Fits | Spare bytes | Index bytes | Middle | Joint | Product | Oracle |')
        print('|---|---|---:|---:|---:|---:|---:|---:|')
        for r in z:
            end='— | — | — | —'
            if r['capacity']:
                end=f"{100*r['middle']/r['digits']:.3f}% | "+' | '.join(mean(r[k]) for k in ('phase','single','oracle'))
            print(f"| {tag(r['mask'])} | {r['capacity']} | {r['spare']:,} | {r['origin']:,} | {end} |")
    print('\n## Gates')
    print()
    for k in ('fits','placement','product','oracle','changed_only'):
        print(f"* {k} — {d[k]}")
    print('* Below the product floor with free layout —',', '.join(tag(m) for m in d['below_product_floor']) or 'none')
    last=d['measured']['right']
    print(f"\nThe single CPU reference took {last['elapsed_s']:.1f} s in total including {last['fetch_s']:.1f} s for data transfer and {last['prepare_s']:.1f} s for the numerical release library. Peak process RSS was {last['rss']:,} bytes. No payload installation or generation was timed.")

if __name__=='__main__':show(json.loads(Path('verdict.json').read_text()))
