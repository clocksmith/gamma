"""Show all releases, including refused rows, repairs and unconstrained alternatives."""
from pathlib import Path
from math import isqrt
from statistics import median
from grade_sphere import read, summarize

def show(root):
    v=summarize(root)
    main=v['primary'];states=main+v['combinations']
    print('# Fitting the magnitude-constrained direction of real Inkling adapters\n')
    print('All errors are Frobenius distances in physical weight units divided by the norm of the original unrounded adapter change, as percentages. The observer uses 20 fractional bits in code units and the gate widens the error bounds for that conversion. Addition, nearest phase rounding and direct repair retain the same factors. The nearest control rounds the continuous optimum, then repair matches the integer energy if possible. A dash marks a construction that failed at least one row.\n')
    print('| Site | Active | Add | Row bound | Nearest | Repaired | Turn | Turn / bound | Pair bound | Pair signed | Row signed oracle |')
    print('| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
    for x in states:
        def field(m):
            a=x['arms'][m]
            return '–' if a['failed'] else f"{a['percent']:.5f}"
        def show(r):return '–' if r is None else f'{r:.5f}'
        print(f"| {x['site']} | {x['active']} | {field('add')} | {x['lower']:.5f} | {field('nearest')} | {field('repaired')} | {field('turn')} | {show(x['multiplier'])} | {x['pair']:.5f} | {field('signed')} | {field('oracle')} |")
    print('\nThe row bound covers every integer vector with the correct total length. The pair bound constrains each adjacent pair separately. Signed controls can permute and change signs within individual pairs or over a complete row. The last six lines pool products before rounding. Source IDs follow the [public roster](../peft_live/README.md). A value such as 126 means the sum of releases 1, 2 and 6.\n')
    print('## Exactness and observed repairs\n')
    print('Rows per site total 2,304. Wrong length counts rows with any change in the integer sum of squares. Inverse misses count rows where the recovery procedure could not return the original words. Repaired and turn failures include every rejected construction. Turn adjustments count single-code movements used to satisfy the exact energy equation. Times in seconds include two passes and hash checks. The heavy checks for comparison methods were performed separately.\n')
    print('| Site | Active | Add wrong length | Nearest wrong length | Nearest misses | Repaired misses | Repaired failures | Turn failures | Turn adjustments | Install | Undo |')
    print('| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
    def seconds(r):return '–' if r is None else f'{r:.3f}'
    for x in states:
        a=x['arms']
        print(f"| {x['site']} | {x['active']} | {a['add']['wrong_length']} | {a['nearest']['wrong_length']} | {a['nearest']['wrong_rows']} | {a['repaired']['wrong_rows']} | {a['repaired']['failed']} | {a['turn']['failed']} | {a['turn']['steps']:,} | {seconds(x['install'])} | {seconds(x['undo'])} |")
    print('\n## Replacing one sum by another\n')
    print('Timings include undoing the source, recomputing the new field, preflight, commit and checks. Every recorded destination was compared with an independent installation from the original codes. The first three columns identify the matrices and active fields. All times are seconds.\n')
    print('| Site | From | To | Preflight | Write | Product, both passes | Recover, both passes | Fit, both passes | Total |')
    print('| ---: | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
    for site in (17,23):
        for a in read(root/str(site)/'stack.json')['live']:
            s=' | '.join(seconds(a[k+'_s']) for k in ('preflight','write','reconstruct','recover','solve'))
            print(f"| {site} | {a['old'] or 'base'} | {a['new'] or 'base'} | {s} | {seconds(a['seconds'])} |")
    print('\n## Predeclared checks\n')
    for key,c in v['passes'].items():print(f"* {key.replace('_',' ')} passed in {c}/18.")
    print(f"* Completed {len(v['transitions'])}/12 aggregate transitions.")
    print(f"* The joint numerical criterion {'passed' if v['qualified'] else 'failed'}.")
    floors=[]
    for m in main:
        t=read(root/str(m['site'])/('set-'+m['active']+'.json'))['arms']['turn']
        e=isqrt(t['rounding']<<64)+1
        upper=isqrt(t['error']<<64)+1+e
        lower=isqrt(t['lower']<<64)-e
        floors.append(((upper-lower)*100000+lower-1)//lower if lower>0 else None)
    if all(x['tests']['exact'] for x in main) and None not in floors:
        print(f"\nRounding against the claim, the largest upper bound on relative excess over the per-site optimum is {max(floors)/1000:.3f}%. Median standalone installation and removal were {median(x['install'] for x in main):.3f} s and {median(x['undo'] for x in main):.3f} s. The turn changed {sum(x['arms']['turn']['changed'] for x in main):,} codes over the eighteen installations.")
    print('\n## Costs and scope\n')
    print(f"One site has 14,155,776 bytes of active codes and 9,216 of scales. A floating-point rank r pair has 21,504r bytes per projection in FP32. The observer and algorithm use binary64 factors for this test, or 43,008r bytes per site, with the original release data verified separately. A three-field transition needs all three factor pairs. No per-row angles or original code arrays persist for undo. The signed pair decoder uses 1,327,104 instruction bytes per site. The full signed oracle is given its permutation free.\n")
    print(f"The C turn uses {v['work']:,} workspace bytes. A 32-row binary64 product or fixed-point field uses 786,432 bytes. Switching can hold two fields, temporary products and both 196,608-byte row tiles. This is in addition to the interpreter and numerical libraries. Total duration was {v['elapsed']:.2f} seconds. Peak RSS, including numerical fitting, auxiliary verifiers and in-memory source processing, was {v['peak']:,} bytes. No other language model layers were resident. No generations were scored.")
if __name__=='__main__':show(Path('measured'))
