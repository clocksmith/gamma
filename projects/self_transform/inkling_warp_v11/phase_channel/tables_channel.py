from audit_channel import score
from reference import NAMES
d=score(False)
print('# Generated training and independently drawn interval coordinates\n')
print('The cost for comparison uses the observed movement proportion times all 644,087,808 weights, rounded up. It adds 4,341,120 changes to pay for every header bit separately. This is a deliberately high charge, taking no credit for the exclusion of the headers from the body. Every arm trained on the same 128 legs and has two new diagnostic sets of 2,048 legs apiece. Each leg carries 128 bits in 142 adjacent offsets. Numbers below are projections of the generated proportion, with **no input from any new Inkling measurement**.\n')
print('| States | Code | Training moves | Best of 96, zero based | Center | Broad | Worst vs binary bound | Projected kernel s |')
print('|---:|---|---:|---:|---:|---:|---:|---:|')
for h in ('16','64'):
    for k in NAMES:
        r=d['rows'][h][k]
        x,y=r['projected']
        print(f"| {h} | {k} | {r['fit']:,} | {r['leading']} | {x:,} | {y:,} | {100*(max(x,y)/196865817.939072-1):+.3f}% | {r['seconds']:.1f} |")
print('\nThe last column scales one encoding and decoding pass using the slower of two median generated sample times to all 15 states. It omits acquisition, factor expansion, reconstruction, repeated preflight, matrix operations and scoring. It does not estimate serving speed. Runtime projection in the gate sums all five methods at the selected width.\n')
if d['winner']:
    h,k=d['winner']
    print(f"The first qualifying width has {h} states and selects **{k}**. The estimated full kernel pass for five methods is {sum(r['seconds'] for r in d['rows'][h].values()):.1f} s.")
    if d['requires_speed']:print('An unchanged implementation at this speed cannot enter the deployment study.')
else:
    print('Neither width qualified. This version cannot enter the deployment study.')
