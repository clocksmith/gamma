"""Tables on full adapter recoveries and generated uniform costs."""
from pathlib import Path
import json


def data(file):return json.loads(Path(file).read_bytes())
def heading(names):
    print()
    row(*names)
    row(*(['---']*len(names)))
def row(*values):
    print('| '+' | '.join(str(a) for a in values)+' |')
def mask(j):return ''.join(c for k,c in enumerate('ABCD') if j>>k&1) or 'Base'
def passed(z):return 'yes' if z else 'no'
def asint(a):return f'{a:,}'
def sci(a):return f'{a:.9g}'


def tables():
    result=data('verdict.json')
    k=result['chosen']
    binary=data('../phase_channel/limits.json')['binary']
    end=data('archive/conclusion.json')
    rows=sorted(result['rows'],key=lambda j:j['mask'])
    prior=data('../phase_fleet/verdict.json')['rows']
    print('# Five reversible functions over the same four released adapters\n')
    print('The actual program is the '+k+' function with '+str(result['states'])+' states. '
          'Every destination is served by one full write of that program after checking all five '
          'forms on each strip. The other four are verified preflight alternatives. Only the selected '
          'program goes through the resident chain and separate reader. All quantities compare '
          'against the ordinary nearest binary16 merge. A change is a different weight word, '
          'regardless of how much data passes through the processor.')
    print('\n## Changes required by the actual library')
    heading(['Mask','Binary','Multilevel','Carry','Phase','Coupled','Best prior','Closest competitor','Saved','1%'])
    for d,t in zip(rows,prior,strict=True):
        assert d['mask']==t['mask']
        row(mask(d['mask']),*(asint(d['arms'][a]['moves']) for a in
            ('binary','multilevel','carry','phase','coupled')),
            asint(min(t[p]['moves'] for p in ('joint','product','parity'))),
            d['other'],asint(d['saved']),passed(d['one_percent']))
    print('\nThe prior control gives each state its best of the three earlier installed methods. '
          'Closest competitor includes all three and the new binary, multilevel and carry controls. '
          'Savings use the actual message. The 1% criterion compares the selected phase path against '
          'the better of multilevel and carry. We also compare it separately against the other phase arm.')
    print('\n## Charge for preserving all four programs')
    heading(['Mask','Header moves','Body moves','Undo bytes','Unassigned bytes','One neighbor','Two neighbors','No neighbor'])
    for d in rows:
        a=d['arms'][k]
        row(mask(d['mask']),*map(asint,(a['header'],a['body'],d['origin'],d['free'],d['one'],d['two'],
            644087808-d['one']-d['two'])))
    print('\nAll fifteen masks must return the same 71,500,900 bytes. Each of the 4,080 headers '
          'uses 133 bytes. Undo storage is the additional local disambiguation data, rounding included. '
          'Unassigned bytes measure spare capacity at a nominal bit per usable position. '
          'The position schedule distributes the payload over all usable widths.')
    print('\n## Numerical error')
    heading(['Mask','Ordinary rounding','Phase displacement','Best comparison','Error to target','Best comparison','Both'])
    for d,t in zip(rows,prior,strict=True):
        earlier=[t[p] for p in ('joint','product','parity')]
        newer=[d['arms'][p] for p in ('binary','multilevel','carry')]
        row(mask(d['mask']),sci(d['ordinary_error']),*(sci(v) for f in ('squared','error') for v in
            (d['arms'][k][f],min(a[f] for a in earlier+newer))),passed(d['improved_error']))
    print('\nAll four columns for the methods are sums of squares. The first pair uses the '
          'ordinary merge as the reference. The second uses the unrounded sum. The two '
          'comparators can be different. The ordinary rounding column uses the unrounded reference.')
    print('\n## Uniform independent requests')
    print('\nThe exact binary lower bound is at least '
          f"{binary['lower']//binary['unit']:,} changes with all positions available free of overhead. "
          'Here the body bits are sampled independently of the released adapter bytes. We charge '
          'every header position as changed and add a simultaneous one-sided allowance. These '
          'cost simulations are separate from the preceding physical placements.')
    heading(['Mask','Legs','Allowance','Phase body','Phase upper','Multilevel upper','Carry upper','Full physical lower','Beats binary by 5%'])
    for d in rows:
        a=d['arms'][k];bound=d['limit']
        row(mask(d['mask']),*map(asint,(d['legs'],d['allowance'],a['uniform'],a['upper'],
            d['arms']['multilevel']['upper'],d['arms']['carry']['upper'],bound['lower']//bound['unit'])),
            passed(a['below_binary']))
    print('\n## Time and space')
    print(f"\nBase acquisition took {end['acquire_s']:.2f} s and initial packing {end['library_s']:.2f} s. "
          f"Total wall time was {end['total_s']:.2f} s. The preflight evaluates all five alternatives "
          'on both actual and generated demand, checks each cast and decodes independently. '
          'Consequently the totals measure the experiment. They cannot predict serving speed.')
    heading(['Stage','Median s','Maximum s','Total s'])
    for name in ('read_s','unpack_s','plan_s','preflight_s','commit_s','total_s'):
        t=result['seconds'][name]
        row(name,*(f"{t[m]:.3f}" for m in ('median','maximum','total')))
    print('\nPeak bytes, including a conservative sum of the two processes at each transition.')
    heading(['Parent','Reader','Combined','Recovery index including headers'])
    row(*(asint(result['peak'][m]) for m in ('parent','child','combined','rank_buffer')))
    heading(['Step','From','To','Read s','Unpack s','Layout s','Preflight s','Commit s','Total s'])
    for i in range(16):
        rec=data(f'archive/{i:02d}.json')
        row(i+1,mask(rec['old']),mask(rec['new']),*(f'{rec[v]:.3f}' for v in
              ('read_s','unpack_s','plan_s','preflight_s','commit_s','total_s')))
    print('\n## Decisions across every state')
    heading(['Requirement','Pass'])
    for key,label in (('exact','Program export and bit restoration'),
                      ('uniform','Uniform upper cost beats binary bound by at least 5%'),
                      ('bank','Fewer changes than all ordinary controls on real adapter bytes'),
                      ('one_percent','At least 1% fewer than both matched nonbinary controls'),
                      ('best_turn','No worse than the other phase method'),
                      ('improves_error','No increase in either squared error against controls')):
        row(label,passed(result[key]))
    print('\nNeither placement nor the uniform comparison measures generated answers. '
          'The fixed random stream is a computational assumption. The bound does not '
          'preclude other nonbinary codes or allocating a separate numerical program.')

if __name__=='__main__':tables()
