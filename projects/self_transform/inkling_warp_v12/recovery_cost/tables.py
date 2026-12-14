"""Fixed-output bounds by active set."""
import json
from pathlib import Path

def line(table):
    print('# How much of the counted ambiguity must be carried?')
    print()
    print('The minimum field depends on all three delivered matrices and the 32,514-word BF16 source alphabet. It has no header. Independent packing uses one field per coordinate. The ratio excludes the three 8-byte lengths and per-site byte padding. The last column includes both. Each alternative has the same 42,467,328-byte live weight allocation.')
    for mode,states in table.items():
        print()
        print('## '+mode.upper()+' active')
        print()
        print('| Active set | Minimum bits | Packed bits | Ratio | Minimum whole bytes | Framed bytes |')
        print('|:--|--:|--:|--:|--:|--:|')
        for key in sorted(states,key=lambda k:(len(k),k)):
            z=states[key]
            print('| {} | {:,} | {:,} | {:.5f} | {:,} | {:,} |'.format(key,z['optimal_bits'],z['packed_bits'],
                         z['ratio'],z['optimal_B'],z['packed_framed_B']))
    print()
    print('The storage minimum applies to a fixed field, given the output and shifts, over all compatible source tensors. It does not incorporate any distribution, registry, model file or weight sharing. A caller allowed to change the delivered numbers can use a different code.')

if __name__=='__main__':line(json.loads(Path('cost.json').read_text()))
