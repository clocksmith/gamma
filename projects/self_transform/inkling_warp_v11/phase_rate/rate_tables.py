"""Readable finite comparison computed from both certificates."""
from fractions import Fraction
from pathlib import Path
import json

def render():
    audit=json.loads(Path('audit.json').read_bytes())
    small=json.loads(Path('small.json').read_bytes())
    print('# Exact finite movement counts\n')
    print('Cost counts changed scalar words. Each pair allows zero or one change of one ordinal step, with both directions available on at least one axis at an interior point. Every payload must be achievable even at the corners. See [PROOF.md](PROOF.md) for the distribution and the treatment of the common random translation.\n')
    print('| Observations | Pairs | Payload bits | Minimum movement as a fraction | Mean | Worst mean over starts without translation |')
    print('| --- | ---: | ---: | ---: | ---: | ---: |')
    for h,n,t in [('xor',3,'Original XOR'),('shear',3,'Optimal parity'),('three',3,'Optimal phase'),('six',6,'Phase construction')]:
        w=small['codes'][h]
        print(f"| {t} | {n} | {4*n//3} | {w['mean']} | {float(Fraction(w['mean'])):.6f} | {w['worst_start']/w['per_start']:.6f} |")
    x=float(Fraction(audit['binary']))
    print(f"| Optimal linear parity | 6 | 8 | {audit['binary']} | {x:.6f} | {x:.6f} |")
    print(f"\nThe change from the best binary code on three pairs is {float(1-Fraction(233,144)/Fraction(13,8)):.4%}. Against the best linear parity result for six pairs the change is {float(Fraction(audit['relative_gain'])):.4%}. The nonlinear binary lower bound is {float(Fraction(audit['nonlinear_bound'])):.6f} on six pairs. Allowing both axes to move gives a weaker counting bound of {675/256:.6f}.\n")
    print('## Six-pair certificate\n')
    print(f"Of {audit['total']:,} multisets, {audit['counts']['rank']:,} do not span the required kernel and {audit['counts']['forbidden']:,} violate coverage. The remaining {audit['counts']['valid']:,} fall into {len(audit['valid'])} of the {audit['classes']} orbits. The checker evaluated {audit['orientations']:,} orientation vectors across feasible representatives. This counts cases before removing symmetry internal to each orbit. Plane labels are zero based. Costs are sums over all 256 messages.\n")
    print('| Six plane indices | Multisets | Best orientation | Equal best | Minimum movement sum |')
    print('| --- | ---: | ---: | ---: | ---: |')
    for r in sorted(audit['valid'],key=lambda r:(r['movement'],r['planes'])):
        print(f"| {', '.join(map(str,r['planes']))} | {r['mass']} | {r['orientation']} | {r['ties']} | {r['movement']} |")
    print('\n## Selected twelve-bit kernel\n')
    print('The least significant two bits give the first pair. The first orientation in the search order breaking all remaining ties is used. Each word in the following decimal list represents one of sixteen possible differences within a single coset.\n')
    opt=audit['optimal']
    print(', '.join(map(str,opt['code'])))
    print('\nMessages by minimum movement, in order from zero through six changes, are '+', '.join(map(str,opt['distribution']))+'.')

if __name__=='__main__':render()
