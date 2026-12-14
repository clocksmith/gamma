from pathlib import Path
from statistics import median
from pt_grade import read,NEW,SITES
import sys

def synthetic():
    x=read('learned/comparison.json')
    print('# Seven shared functions trained before testing public adapters\n')
    print('Mean squared distortion at 1, 2 and 3 bits per real coefficient. Each cell uses 1,024 different 128-pair sequences. The same two sets of sequences are used for all rates and methods. The mean gives the six cells equal weight on a logarithmic scale. Bytes count the parameters for all three rates together.\n')
    print('| Function | B | Gaussian 1 | 2 | 3 | Laplace 1 | 2 | 3 | Mean | Training s |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for m in NEW:
        z=x['methods'][m]
        v=z['validation']
        print(f"| {m} | {z['size']} | "+' | '.join(f"{d['mse']:.5f}" for d in v['cells'])+f" | {v['geometric']:.5f} | {z['training_s']:.2f} |")
    r=x['selection']
    print(f"\nSelected **{r['choice']}**. Lower error than {len(r['better_than'])}/3 compact controls, ratio to the independent centers {r['vs_free']:.4f}. Synthetic comparison passed = {r['passed']}. Training through scoring took {x['elapsed_s']:.2f} seconds. Peak process RSS {x['rss']:,} on {x['platform']} (bytes on macOS).")

def public():
    v=read('verdict.json')
    rows=[read(Path('measured')/str(l)/f'{i:02d}.json') for l in SITES for i in range(1,10)]
    print('# Compression of published attention updates\n')
    print('Geometric mean over the nine releases after pooling squared errors and target energies within each release across layers 11, 17 and 23. The no-path comparison replays the earlier adaptive phase code with a head turn. Installation and removal include recomputing paths from bytes, two grid checks and preflight. The first installation also charges the separate Frobenius calculation. Timings are CPU medians in milliseconds across projections, not whole-model serving times.\n')
    print('| Function | Relative error | Paths | Coefficient pairs on paths | Median fit s | First install ms | Repeat ms | First undo ms | Max expanded factors B |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for m in ('earlier',*NEW):
        cells=[z['arms'][m] for z in rows]
        k=[1000*median(y[a]['total_s'] for y in cells) for a in ('apply','repeat','undo')]
        print(f"| {m} | {v['geometric'][m]:.4%} | {v['paths'].get(m,0)} | {v['pairs'].get(m,0):,} | {median(y['fit_s'] for y in cells):.3f} | "+' | '.join(f'{v:.2f}' for v in k)+f" | {max(x['apply']['expanded_bytes'] for x in cells):,} |")
    print(f"\nBenchmark values at the same budget include {v['geometric']['old/four8']:.4%} for rank eight in four bits and {v['geometric']['old/byte4']:.4%} for rank four in eight bits. The best alternative is picked separately for each release from all ten earlier methods and the compact controls. It gets access to the scores. The winner among the three proposed maps was fixed by the independent synthetic data.\n")
    print('| Release | Selected error | Best compact control | Error | Ratio | Ratio to free |')
    print('|---|---:|---|---:|---:|---:|')
    for z in v['releases']:
        print(f"| {z['release']} | {z['error'][v['winner']]:.4%} | {z['rival']} | {z['error'][z['rival']]:.4%} | {z['ratio']:.5f} | {z['free_ratio']:.5f} |")
    print('\n| Publisher | Selected / control | Selected / free |')
    print('|---|---:|---:|')
    for key,r in v['publishers'].items():print(f"| {key} | {r['ratio']:.5f} | {r['free_ratio']:.5f} |")
    print(f"\nSelected **{v['winner']}**, margin in {v['margin_count']}/7 groups. Across publishers the ratios were {v['ratio']:.5f} against the strongest compact alternatives and {v['free_ratio']:.5f} against free. Query transfer eligible = {v['qualifies']}. All {v['programs']} programs deployed twice for {v['inverses']} exact restorations.\n")
    stamp=read('measured/timing.json')
    print(f"Total time {stamp['elapsed_s']:.1f} s including {stamp['load_s']:.1f} s for setup and fetching numeric files and {sum(x['common_s'] for x in rows):.1f} s shared decomposition and ordinary coefficient preparation. Peak process RSS {stamp['peak_rss']:,} on {stamp['platform']} (bytes on macOS). The reference also keeps teacher changes and fitting arrays. It does not measure minimal application memory.")

if __name__=='__main__':
    if sys.argv[1:]==['train']:synthetic()
    elif len(sys.argv)==1:public()
    else:raise ValueError('unknown argument')
