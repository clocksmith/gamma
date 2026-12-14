"""Readable attribution and per-adapter results from the frozen comparator."""
from report_budget import summarize,read,rows
from pathlib import Path
from statistics import mean,median
import math
root=Path('measured')
summary=summarize(root)
order=['four8','byte4','uniform','scalar','vector','vector_turn','vector_turn_live','phase','phase_turn','phase_turn_live']
names=['Rank 8 at four bits','Rank 4 at eight bits','Adaptive uniform','Adaptive scalar','Vector','Vector + field turn','Vector + live turn','Phase alphabet','Phase + field turn','Phase + live turn']
def pct(n):return f'{100*n:.4f}%'
def ratio(n):return f'{100*(1-n):+.3f}%'
def yn(z):return '**yes**' if z else '**no**'
print('# How accurately do the programs reconstruct a public adapter update?\n')
print('Each entry gives the mean relative Frobenius error on the learned update after executing the actual program. Lower is better. Each site has nine adapters. All packets are 21,760 bytes at each site. Layer 11 was reserved for transfer. The adapters themselves occur in all three columns.\n')
print('| Decoder and realization | Layer 17 | Layer 23 | Layer 11 |')
print('|---|---:|---:|---:|')
d=summary['results']
for a,z in zip(order,names):
    print('| '+z+' | '+' | '.join(pct(d[str(k)]['means'][a]) for k in (17,23,11))+' |')
key=summary['training']['winner']
print(f"\nThe [decision rule](DECISION.md) chose **{names[order.index(key)]}** using 17 and 23 only. On layer 11, {d['11']['groups_passing']}/7 publisher groups achieved at least 1% relative improvement against the best eligible control on each matrix. Geometric test passed {yn(summary['transfer'])}. In the paired realization check, the live lift beat field-only translation in {d['11']['live_wins']}/7 groups. Test for rotating the original weights passed {yn(summary['live_advantage'])}.\n")
print('## Transfer by publisher\n')
print('Positive means less error. The first column uses the selected alphabet against the strongest non-phase-alphabet control for each target. The second compares live to field-only for the same turned phase packet. Ratios are geometrically averaged within publisher.\n')
print('| Publisher | Alphabet improvement | Live improvement |')
print('|---|---:|---:|')
for source,vs in d['11']['source_ratios'].items():print(f'| {source} | {ratio(vs[0])} | {ratio(vs[1])} |')
print('\n## Every matrix\n')
print('Phase uses counts individual left or right factors using a concentric or twisted alphabet. The rates count bits per real coefficient, allocated in order of singular value. Trailing omitted terms are suppressed. Turned heads counts nonzero head angles in the turned phase packet. Each adapter link includes the fits, per-sweep losses, individual hashes and timings.\n')
for k in (17,23,11):
    print(f'### Layer {k}\n')
    print('| Source | Best control | Control | Chosen | Phase uses | Rates | Turned heads |')
    print('|---|---|---:|---:|---:|---|---:|')
    for item,row in zip(d[str(k)]['entries'],rows(root,k)):
        i=item['index']
        name=row['repo'].split('/')[0]
        if name=='harness-hub':name+=' '+['pi','codex','opencode'][i-3]
        ctrl=item['control']
        rates=row['arms'][key]['rates']
        string=''.join(str(n) for n in rates).rstrip('0')
        paired=sum(item['alphabet_histogram'].values())
        total=2*len(row['arms'][key]['descriptor'])
        count=sum(x!=0 for x in row['arms']['phase_turn']['angles'])
        v=item['relative']
        print(f"| [{name}](measured/{k}/{i:02d}.json) | {names[order.index(ctrl)]} | {pct(v[ctrl])} | {pct(v[key])} | {paired}/{total} | {string} | {count} |")
    print()
allrows=[z for k in (17,23,11) for z in rows(root,k)]
print('## Costs on the host reference\n')
print('Median seconds over 27 projections. All fitting families share a table of starting responses. Live rows reuse the corresponding field fits. Application includes evaluation against a dense target. Reversal decodes the same packet, checks all intermediates, commits and checks the restored digest. Each pass covers one matrix. A single pass per projection gives no latency bound.\n')
print('| Arm | Fit after common work | Apply and measure | Undo | Expanded factors (max B) | Alphabets (B) |')
print('|---|---:|---:|---:|---:|---:|')
for name,label in zip(order,names):
    obs=[z['arms'][name] for z in allrows]
    fit='shared' if name.endswith('live') else f"{median(z['fit_s'] for z in obs):.4f}"
    print(f"| {label} | {fit} | {median(z['apply']['total_s'] for z in obs):.4f} | {median(z['undo']['total_s'] for z in obs):.4f} | {max(z['apply']['expanded_bytes'] for z in obs):,} | {obs[0].get('alphabet_bytes',0):,} |")
t=read(root/'timing.json')
print(f"\nMedian initial SVD and reference preparation {median(z['preparation_s'] for z in allrows):.4f} s. Preparing candidate responses for all adaptive families together took {median(z['all_starting_responses_s'] for z in allrows):.4f} s. {summary['total_restorations']} exact inverse checks. Elapsed time in the fitting process including the pinned source reads was {t['elapsed_s']:.2f} s. Its high-water RSS was {t['peak_rss']:,} bytes on macOS. The reference intentionally keeps inputs to measure errors. No saved clean matrix enters the inverse.")
