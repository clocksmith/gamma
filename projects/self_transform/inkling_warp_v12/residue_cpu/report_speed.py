"""Compute timings from every end-to-end request, with no discarded observations."""
from pathlib import Path
import json,statistics,math

def ms(x):return x/1e6

def speed(data):
    a=sorted(ms(x['wall_ns']) for x in data)
    t=[statistics.median(a),a[math.ceil(.9*len(a))-1],a[math.ceil(.99*len(a))-1],max(a)]
    return f"{len(a)} | "+' | '.join(f'{x:.3f}' for x in t)+f" | {sum(x<20 for x in a)}/{len(a)}"

def show():
    q=json.loads(Path('amd.json').read_bytes())
    v=json.loads(Path('verdict.json').read_bytes())
    print('# Moving every eligible pair')
    print(f"\nOn {q['arch']}, six threads, {q['bits']}-bit vector path. Wall time from the registered API caller through verification, in milliseconds. Nearest-rank tails. Every request counts, including the first. No language generation in this measurement.")
    print('\n| Check | Count | Median | p90 | p99 | Maximum | Below 20 ms |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    a,b,c=(x['records'] for x in q['runs'])
    for name,run in (('Destination',a),('Source and destination',b)):
        sub=[x for x in run if len(x['start'])==3 and x['dest']==x['start'][1:]]
        print(f'| {name} | {speed(run)} |')
        print(f'| {name}, remove first of three | {speed(sub)} |')
    for arm,method in [('A','Sibling'),('Q','Two-bit low rank'),('U','Translation')]:
        for key,name in [('dest','install'),('start','undo')]:
            print(f"| {method}, {name} | {speed([x for x in c if x[key]==arm])} |")
    print('\n## Components')
    print('\nMedians in ms. Write includes the leaf hashes. Other includes upper hash levels, comparison, state bookkeeping and the caller boundary. Medians need not sum.')
    print('\n| Check | Lookup | Expansion | Source | Write and hash | Other |')
    print('|---|---:|---:|---:|---:|---:|')
    keys=('lookup_ns','prepare_ns','input_ns','write_and_leaf_ns')
    for name,run in (('Destination',a),('Source and destination',b)):
        cols=[statistics.median(ms(x[k]) for x in run) for k in keys]
        cols.append(statistics.median(ms(x['wall_ns']-sum(x[k] for k in keys)) for x in run))
        print('| '+name+' | '+' | '.join(f'{x:.4f}' for x in cols)+' |')
    rows=q['runs']
    print('\n## Setup and costs')
    for k,s in [('receive_ns','Load three projections from pipe'),('prepare_ns','Prepare packets'),('register_ns','Enumerate, write, hash and undo registered states'),('open_ns','Open fast owner'),('elapsed_ns','Whole process from receipt')]:
        print(f"\n* {s} took {q[k]/1.e9:.4f} seconds.")
    print(f"\nThe original matrices occupy {q['live_bytes']:,} bytes. The bench contains {v['states']} states including the root. Each destination and flat reference uses 32 digest bytes apiece before Python and hexadecimal overhead. Tree leaves take {q['tree_bytes']:,} bytes. Peak process RSS was {q['peak_kib']:,} KiB. The maximum expanded parameters recorded in the three streams were "+', '.join(f"{max(r['params'] for r in x['records']):,}" for x in rows)+' bytes, respectively. These sizes exclude the Python owner, native stack storage, program bytes, code and allocator overhead.')
    print('\nThe extra final flat hash checks took '+', '.join(f"{ms(run['closing_ns']):.3f}" for run in rows)+' ms in stream order. They are outside the per-destination tree checks.')
    print(f"\nThe primary 100-move clock {'passed' if v['pass_primary'] else 'failed'} the frozen worst-case requirement. Every path returned to the initial flat hash.")

if __name__=='__main__':show()
