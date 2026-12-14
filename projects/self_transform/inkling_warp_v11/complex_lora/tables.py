"""Aggregate from the scalar and per-matrix numerical records only."""
from pathlib import Path
import json,statistics
from compare_cx import compare,ALL,NONLINEAR
s=compare(Path('measured'))
names=['sergiogmn','Hermes','pi','Codex','OpenCode','AntiLoop','Blender','URL','Kernel']
def percent(x):return f'{100*x:.4f}'
def med(values):return statistics.median(values)
print('# Compact approximation of public attention updates\n')
choice=s['selection']['winner']
print(f'The layer-17 rule chose **{choice}** among the three paired lifts. The layer-23 gate passed in **{s["results"]["23"]["passing"]} of 7** source groups. Lower errors are better. All entries below are percentages of the target update norm, averaged with one vote per adapter. The final row allows a different baseline for each projection.\n')
print('| Method | Layer 17 | Layer 23 |')
print('|---|---:|---:|')
for name in ALL:
    print(f'| {name} | '+ ' | '.join(percent(x['mean'][name]) for x in s['results'].values())+' |')
for label,calc in [('Exact rank 8 in real arithmetic',lambda i:i['rank8']),('Nearest lattice with full update',lambda i:i['floor']),
                   ('Best budget control by site',lambda i:i['errors'][i['best_control']])]:
    print(f'| {label} | '+' | '.join(percent(statistics.mean(calc(i) for i in x['items'])) for x in s['results'].values())+' |')
print('\nThe real rank-eight and nearest-lattice rows are separate references. The latter has all of the original factors. Neither has the common packet limit.\n')
for layer,trial in s['results'].items():
    print(f'## Layer {layer}\n')
    print('| Public adapter | Best control | Error | Trained translation | Cayley | Harmonic | Radial |')
    print('|---|---|---:|---:|---:|---:|---:|')
    for i in trial['items']:
        a=i['index']
        control=i['best_control']
        line=' | '.join(percent(i['errors'][f]) for f in [control,'linear',*NONLINEAR])
        print(f'| [{names[a-1]}](measured/{layer}/{a:02d}.json) | {control} | {line} |')
    print()
print('## Cost per application on the Mac\n')
print('One math thread. Time in milliseconds. The write pass includes the displacement calculation on apply. Both transitions include a digest before and after and an independent overflow pass. These timings measure a Python and PyTorch CPU reference, with no token inference. Each row summarizes eighteen applications.\n')
records=[json.loads(file.read_text()) for file in sorted(Path('measured').glob('??/??.json'))]
print('| Method | Median fit | Median apply | Median undo | Worst undo | Exact returns |')
print('|---|---:|---:|---:|---:|---:|')
for name in ALL:
    arms=[r['arms'][name] for r in records]
    init=[1000*(a['fit_s']+a['initial_s']) for a in arms]
    write=[1000*a['apply']['total_s'] for a in arms]
    read=[1000*a['undo']['total_s'] for a in arms]
    exact=sum(a['undo']['sha']==r['initial'] for a,r in zip(arms,records))
    print(f'| {name} | {med(init):.2f} | {med(write):.2f} | {med(read):.2f} | {max(read):.2f} | {exact}/{len(records)} |')
run=json.loads(Path('measured/timing.json').read_text())
print(f'\nThe run took {run["elapsed_s"]:.2f} seconds after obtaining the base matrices, including fetching and checking the published factors again. Peak process RSS was {run["peak_rss"]:,} bytes. The median shared target construction and SVD took {1000*med(r["preparation_s"] for r in records):.2f} ms per matrix. Each Q16 array has 14,155,776 bytes and 9,216 bytes of row scales. The offline target is 56,623,104 bytes per matrix. Neither the target nor the singular vectors are inputs to the inverse. The active decoder expands the factors into 64-bit working arrays and computes 64 rows at a time.\n')
print('## Transfer by source\n')
print('Selected error divided by the minimum control error, combined as a geometric mean within each publisher. The target is at most 0.99 for every group.\n')
for g,ratio in s['results']['23']['by_source'].items():print(f'* {g} measured {ratio:.4f}.')
