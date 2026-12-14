"""Descriptive scores of all the training requests. No labels were reserved for testing."""
from pathlib import Path
import json
m=json.loads(Path('meta.json').read_text())
v=json.loads(Path('verdict.json').read_text())
print('# Does saturation hide correct winners?\n')
print('Every column below concerns the 512 fitting inputs. Both programs start from the 64 archived BF16 rows converted to FP32. The third component adds one scalar to all contender scores, with a different value for each input. In real arithmetic all pairwise gaps before the cap agree. That need not hold with rounded factors.\n')
print(f"Range of the widest original row {v['max_base_range']:.5g}. The locked rule fixed the score gap coefficient at {v['c']}. The unchanged base fitted {v['base']['correct']}/512.\n")
print('| Factors | Bytes | Raw strict | Raw winners | Capped strict | Capped winners | Top ties | Losses on target ties |')
print('|---|---:|---:|---:|---:|---:|---:|---:|')
for key,z in v['arms'].items():
    a,b=z['raw'],z['cap']
    print(f"| {key} | {z['bytes']:,} | {a['strict']} | {a['correct']} | {b['strict']} | {b['correct']} | {b['ties_at_top']} | {b['tie_losses']} |")
print('\nRaw gaps are the target score minus the highest other score. The next table compares every raw gap against the ideal squared-distance gap and checks the arithmetic using a second matrix product. Norms are Frobenius norms of the complete change to the original 64 rows. Error columns use the maximum absolute error. The double calculation uses the stored factors with the reference FP32 base scores.\n')
print('| Factors | Norm | Smallest gap | Capped min. gap | Gap error | FP32 vs double | Capped vs double |')
print('|---|---:|---:|---:|---:|---:|---:|')
for key,z in v['arms'].items():
    print(f"| {key} | {z['weight_norm']:.5g} | {z['raw']['min_gap']:.5g} | {z['cap']['min_gap']:.5g} | {z['max_margin_error']:.5g} | {z['max_fp32_deviation']:.5g} | {z['max_cap_deviation']:.5g} |")
print('\nHere single and half refer to FP32 and FP16 storage. Both multiply in FP32. Exact equality at the largest score counts as a top tie, including ties between two wrong classes. The lowest index wins. Payload sizes count only the floating-point factors, without a file envelope. The rank-two files are prefixes of the rank-three files.\n')
for name,vv in zip(['Two FP32 components give strict raw winners','The cap loses a target on a tie','Three FP32 components give strict raw and capped winners'],v['gates'],strict=True):
    print('* '+name+' — '+('pass' if vv else 'fail')+'.')
print(f"\nAll fits, matrix products and score-file writes inside the interpolation function took {m['seconds']:.4f} s on one CPU thread. Peak process memory was {m['process_peak_kib']/1024:.2f} MiB. This excludes full-model feature extraction. Training labels were supplied to the linear system. Even a positive outcome demonstrates interpolation only.")
