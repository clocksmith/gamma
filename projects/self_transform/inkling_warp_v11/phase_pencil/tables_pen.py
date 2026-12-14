"""Render all paired comparisons, keeping geometric and deployment errors separate."""
import grade_pen as g


def table(labels,data):
    print()
    print('| '+' | '.join(labels)+' |')
    print('|'+'---|'*len(labels))
    for row in data:
        g.verify(len(labels)==len(row))
        print('| '+' | '.join(str(c) for c in row)+' |')


def case(q):
    return str(q['a'])+' + '+str(q['b'])


def main():
    v=g.read('verdict.json')
    print('# All paired releases, 16 common directions')
    print('\nThe [adapter index](../peft_live/SPECTRA.md) supplies the original release order. Restrict both training and the reach calculation to layers 11, 17 and 23. Give each of the six changes equal weight after normalization to unit Frobenius length. Smaller relative root mean squared errors are better.')
    print('\n## Could an ideal shared program work?')
    print('\nThe floor is a lower bound on error even before paying for finite coefficients. Fit uses the common real bases and two unrestricted full cores. Split assigns sixteen independent directions optimally between the two targets. Path is the numerical coefficient error of the earlier two 21,760-byte free-path programs. Last is the error of those programs after installation. Only the first four numbers enter the width comparison. Room requires the floor to be at least 1% below both Split and Path.')
    table(['Pair','Floor','Fit','Split','Path','Installed','Room'],[
        [case(q),*(f"{q[k]:.7f}" for k in ('min','fit','separate','reference','grid')),q['prospect']]
        for q in v['pairs']])
    print('\n## How many coupled blocks are necessary for these finite targets?')
    print('\nResults are for the fitted core only. Roots are counted with exact arithmetic. The two fits test numerical reconstruction of the rounded cores using the indicated basis change. An unresolved site counts as a miss. The last column counts the sites with a nonreal pair and a successful complex reconstruction.')
    table(['Pair','At 11','At 17','At 23','Complex fits / 3','Real mixer fits / 3','Coupled fits'],[
        [case(q),*(p['planes'] if p['planes'] is not None else 'Unresolved' for p in q['sites']),
         *(sum(t[k] for t in q['sites']) for k in ('rotation','real')),q['certified_sites']] for q in v['pairs']])
    print('\n## Checks and work')
    table(['Question','Count'],[
        ('Room for the required gain out of 36',v['potential_pairs']),
        ('Within 1e-7 of comparison boundary',v['close_calls']),
        ('Simple regular core pairs out of 108',v['resolved']),
        ('Pairs with a nonreal root out of 108',v['pencils_with_nonreal']),
        ('Accurate complex fits out of 108',v['fits']),
        ('Accurate real mixer fits out of 108',v['real_fits']),
        ('At least two successful sites requiring coupling out of 36',v['function_pairs'])])
    m=g.read('results/summary.json')
    print(f"\nThe largest difference between the two energy calculations was {v['spectral_check']:.4g}. Numerical acquisition took {m['acquisition_s']:.2f} s. The complete fit and all in-memory certificates took {m['seconds']:.2f} s including acquisition. Peak RSS was {m['peak']:,} B. This covers one CPU process. No inference, deployment or blind evaluation was performed.")
    print('\nAll polynomials, costs and outcomes appear in the [layer 11](results/11.json), [layer 17](results/17.json) and [layer 23](results/23.json) files. The [proof](PROOF.md) gives the scope of each certificate.')


if __name__=='__main__':main()
