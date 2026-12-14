"""Format results from the measured file without importing the encoder."""
import json
from pathlib import Path
import statistics


def read(path):
    return json.loads(Path(path).read_bytes())


def report(data):
    p=data['summary']
    a=data['actual']
    print('# Four commands per two BF16 weights\n')
    print('A value of one means the absolute cap of 1/256. Higher is better. '
          'The column marked fixed uses signs at the shell magnitudes. '
          'The optimal sign column uses the top square with no exchange. '
          'Every mean here weights distinct input states equally.\n')
    print('| State bits | States | Phase mean | Optimal sign mean | Fixed mean | Ratio to optimal signs | Phase minimum | Optimal sign minimum |')
    print('|---:|---:|---:|---:|---:|---:|---:|---:|')
    for q in p:
        c=q['measure']
        print(f"| {q['bits']} | {q['states']:,} | {c['phase'][0]:.8g} | {c['scalar'][0]:.8g} | {c['sign'][0]:.8g} | "
              f"{q['ratio']:.4f} | {c['phase'][1]:.6g} | {c['scalar'][1]:.6g} |")
    print('\nThe minimum is reported for each selected construction. The sum theorem concerns sorted prefixes. '
          'It does not establish that the last term of a prefix is optimal on its own.\n')
    print('| State bits | Encodes and inverses | Bytes for boundaries | Bytes expanded | Cutoff ties retained |')
    print('|---:|---:|---:|---:|---:|')
    for q in p:
        print(f"| {q['bits']} | {q['tests']:,} | {q['packed']:,} | {q['expanded']:,} | {len(q['cut'])} |")
    print('\n## Starting weights on the 64 Inkling rows\n')
    sizes=[k for i,k in a['exp_bits']]
    print(f"{len(sizes)} rows fit an exponent slot of 6,912 bits. "
          f"Another {a['words']:,} bytes carry signs and mantissas. "
          f"The fixed state field takes {64*a['slot']:,} bytes across the 64 rows. "
          f"This leaves 18,432 bytes of commands inside {a['words']*2:,} bytes of ordinary BF16 weights. "
          "Only activated and accepted representations are counted. "
          "The choice of code and its decoder must also be known.")
    if sizes:
        print(f"\nExponent lengths in bits range from {min(sizes):,} to {max(sizes):,}, with "
              f"median {statistics.median(sizes):,.1f}. The smallest unused portion on accepted rows is "
              f"{6912-max(sizes):,} bits. The exponents use {sum(sizes):,} bits in total.")
    if not a['rejected']:
        print(f"\nThere are {a['distinct']:,} distinct states in 73,728 positions. "
              "The public positional shuffle is fixed before observing their frequencies.\n")
        print('| Code | Mean over positions | Smallest observed | Best possible mean with free relabeling |')
        print('|---|---:|---:|---:|')
        for k,label in [('phase','Quarter turns'),('scalar','Optimal signs'),('sign','Fixed signs at shell points')]:
            val=a['observed'][k]
            m={'scalar':'ideal_sign','phase':'ideal_phase'}.get(k)
            v=f"{a[m]:.8g}" if m else '—'
            print(f'| {label} | {val[0]:.8g} | {val[1]:.8g} | {v} |')
        print(f"\nThe fixed turn assignment achieved {a['empirical']:.5f} times the response of signs with free relabeling. "
              f"With free relabeling on both sides the ratio is {a['ideal_phase']/a['ideal_sign']:.5f}. "
              "Neither free ordering is deployed. Neither uses evidence from a fitted task.")
    else:
        print('\nThe carrier failed. The fixed-budget readout cannot run.')
    print(f"\nThe uniform hundredfold gate is {'met' if data['hundred_uniform'] else 'missed'}. "
          f"The observed gate is { {None:'untested',False:'missed',True:'met'}[data['hundred_observed']] }. "
          "Neither can follow solely from the optimality theorem.")
    print(f"\nThe full enumeration and row check took {data['elapsed_s']:.2f} seconds. "
          f"Peak RSS was {data['rss']:,} bytes. These are verifier costs, not deployment times.")


if __name__=='__main__':
    report(read('measured.json'))
