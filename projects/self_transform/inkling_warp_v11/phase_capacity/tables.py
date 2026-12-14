from pathlib import Path
from audit import read,assess
import json


def name(k):return ''.join(c for i,c in enumerate('ABC') if k&(1<<i))


def show(v):
    print('# What would fit using only parity observations?\n')
    print('The alphabet reports actual maxima up to three pairs. A message maps to a disjoint class containing at least the stated number of observable states. All counts concern the uniform all-start requirement. Encoding at most one move uses either coordinate or leaves both words unchanged.\n')
    print('| Pairs | Minimum class | Maximum messages | Choices with 0, 1, 2, 3 moves |')
    print('| ---: | ---: | ---: | --- |')
    for b in read('capacities.json')['blocks']:
        counts=[b['minimum_moves'].get(str(i),0) for i in range(4)]
        assert sum(counts)==b['states']*b['symbols']
        print(f"| {b['p']} | {b['minimum']} | {b['symbols']} | {', '.join(str(x) for x in counts)} |")
    print('\nEach move count uses the fewest moves to encode one message from one start with the selected optimal-size code. The three-pair check visits all 1,024 combinations.\n')
    size=v['body']
    print(f"Current numerical payload is {size:,} bytes. Giving three-pair parity coding all {v['pairmax']:,} pairs and free framing gives {v['three']:,} bytes. The difference is {size-v['three']:+,} bytes. The real framing uses {v['overhead']} release bytes and the per-strip headers and origin tape below.\n")
    print('| Mask | Eligible pairs | Three-pair bytes | Headers | Origin | Deficit | Sites too small /120 |')
    print('| --- | ---: | ---: | ---: | ---: | ---: | ---: |')
    for k,x in sorted(v['active'].items()):
        print(f"| {name(k)} | {x['pairs']:,} | {x['available']:,} | {x['frames']:,} | {x['tape']:,} | {x['difference']:+,} | {len(x['short'])} |")
    print('\nEach site comparison pools all its strips. A positive deficit already assumes perfect repacking. The exact layout can do no better. Actual state transitions are reported in [the main numerical comparison](../native_library/TABLES.md).\n')
    print('## Optimistic upper bounds for joint binary-coordinate codes\n')
    print('Each row allows independent blocks of at most the specified size at any mixture of lengths. The column for whole output bits includes all linear syndromes. The other column even allows fractional bits by packing nonbinary messages across blocks. Each decoder observes only both parities. The bounds grant every weight pair and no overhead. The recurrence is an upper bound, with no construction implied in the larger rows.\n')
    print('| Pairs per block | Minimum class bound at this length | Whole output bits, bytes | Arbitrary labels, bytes |')
    print('| ---: | ---: | ---: | ---: |')
    x=v['alphabet']
    for b in read('capacities.json')['bounds']:
        p=b['p']
        if p>12 and p not in (16,24,32,48,64,128):continue
        a,c=(x[k]['values'][p-1][4] for k in ('binary','unrestricted'))
        print(f"| {p} | {b['minimum']:,} | {a:,} | {c:,} |")
    print(f"\nWithout changing the stream, this argument excludes independent blocks through {x['binary']['last']} pairs for whole binary outputs and through {x['unrestricted']['last']} for arbitrary labels. Read the [proof and assumptions](PROOF.md) before using these limits. They are conditional on the observed feature and the payload size, and cannot rule out a better compressor.")


if __name__=='__main__':
    v=assess(Path('../native_library/measured'))
    assert json.loads(json.dumps(v))==read('result.json')
    show(v)
