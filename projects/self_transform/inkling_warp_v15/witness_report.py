"""Compare a single per-slot table to pointwise reachability without propagating changes."""
from recount import RAW,require
import json
import sys

events=[json.loads(s) for s in (RAW/(sys.argv[1]+'.jsonl')).read_text().splitlines()]
print('# Applying one table across unmodified input positions\n')
print('The table at each slot was selected for that demonstration count. Only the bare-prompt combination '
      'was serialized and checked in a live factual replay. All membership changes below are on frozen prompt '
      'states. A changed state can alter the input to the next slot.\n')
print('| Examples | Decisions | Membership changed | Share | Individual certificates |')
print('|---:|---:|---:|---:|---:|')
for n in ('0','1','2','4'):
    slots=[s for s in events if s.get('where')==n and 'one_witness' in s]
    require([s['slot'] for s in slots]==list(range(18,42)),'slots')
    total,hits,lo=[sum(s[k] for s in slots) for k in ('n','one_witness','guaranteed')]
    print(f'| {n} | {total:,} | {hits:,} | {100*hits/total:.3f}% | {lo:,} |')
