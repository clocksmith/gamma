from score_joint import compare
from pathlib import Path
r=compare(Path('records'),Path('../query17/runs'),Path('../duel'))
z=r['training']
yes=lambda v:'pass' if v else 'fail'
print('# Same total rank across three projections\n')
print(f"The 25-update split fit got {z['correct']}/48 decisions, {z['ordered']}/24 ordered pairs and {z['complete_pairs']}/24 complete pairs on its fitting cases. Mean binary loss was {z['bce']:.5f}.\n")
print('| Arm | Right /32 | Ordered /16 | Complete /16 | Right on unrelated /16 | Broken on unrelated |')
print('|---|---:|---:|---:|---:|---|')
for family in ('validation','external'):
    for name,x in r[family].items():
        keep=r['retention'].get(name)
        hits=keep['correct'] if keep else '–'
        broke=(', '.join(keep['broken']) or 'none') if keep else '–'
        print(f"| {name} | {x['correct']} | {x['ordered']} | {x['complete_pairs']} | {hits} | {broke} |")
joint=r['validation']['joint']
print(f"\nFit **{yes(r['fit_pass'])}**. Split criterion **{yes(r['split_pass'])}**. Compared with all controls including retention **{yes(r['competitive'])}**. These are development cases.\n")
print('Corrected compared with base — '+(', '.join(joint['corrected_ids']) or 'none')+'.\n')
print('Broken compared with base — '+(', '.join(joint['broken_ids']) or 'none')+'.\n')
print('## Does the query step newly saturate the heads?\n')
print('At each invocation there are 48 answer positions and 24 heads. Each intervention holds keys, biases, the sink and the input fixed at that invocation. The radial column measures the share of raw squared movement suppressed in the radial direction by the local derivative. Finite is the fraction reaching the output after the actual step. Total variation includes the sink.\n')
print('| Fit | Pass | Already clamped | Entered | Left | Net change | Radial | Finite | Median total variation | Winner changed |')
print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
for tag,rows in r['local'].items():
    for x in rows:
        print(f"| {tag} | {x['use']} | {x['before']} | {x['entered']} | {x['exited']} | {x['net']:+.3%} | {x['radial']:.3%} | {x['finite']:.3%} | {x['variation']:.6f} | {x['switched']:.3%} |")
print(f"\nThe strong clamp prediction for the earlier one-percent query-only initialization was a **{yes(r['strong_clamp'])}**. All three thresholds must hold in each pass. The [raw intervention data](records/local.jsonl) and [scores](records/verdict.json) cover both initial and fitted displacements.\n")
print(f"Total CPU time elapsed {r['wall_s']:.1f} s, training loop {r['train_s']:.1f} s. Peak RSS {r['peak_kib']:,} KiB. The three FP32 adapters use 172,032 bytes in total, the same as each of the earlier two-site baselines.")

from turnover import turnover
print()
turnover()
