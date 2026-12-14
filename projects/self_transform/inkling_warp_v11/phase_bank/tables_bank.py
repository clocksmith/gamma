"""Report all predeclared states, separating ordinal changes from physical distortion."""
import json
from statistics import median
from pathlib import Path

NAMES=('xor3','shear3','phase3','linear6','phase6','direct4','free6')
def active(mask):
    return ''.join(s for i,s in enumerate('ABC') if mask>>i&1) or 'base'
def show(fields):
    print('| '+' | '.join(map(str,fields))+' |')
def head(*fields):
    print()
    show(fields)
    show(['---']*len(fields))
def bounds(data,fmt):
    return format(min(data),fmt)+' to '+format(max(data),fmt)
def report(full,info):
    print('# Reversible storage in real merged projections\n')
    print('A, B and C denote numeric releases 1, 2 and 6 in the pinned adapter list. '
          'All costs below use the same library of {:,} bytes in {:,} resident binary16 bytes.'
          .format(full['inputs'],full['active_bytes']))
    print('\n## Prespecified checks\n')
    gates=full['tests']
    showgate={'all_verified':'Every arm covers all seven sets, direct BC and two base returns',
              'binary_feasible':'At least one binary one-axis code carries every set',
              'movement':'Phase six reduces changes by at least 3% against every one-axis parity control on every nonempty set',
              'fidelity':'Phase six never increases squared displacement against those controls',
              'triple':'Phase three changes fewer words than sheared parity three throughout'}
    for k,v in showgate.items():
        print('* **{}** — {}'.format({True:'Yes',False:'No',None:'Unscored'}[gates.get(k)],v))
    if 'by_control' in gates:
        print('\n## Phase six against each alternative\n')
        print('Range over all seven different nonempty sets. Positive savings favor phase six. '
              'Ratios below one favor phase six. Both distortion columns are ratios of sums of squares. '
              'The first measures distance from ordinary rounded weights, the second from the unrounded merge.')
        head('Alternative','Changes saved','Displacement ratio','Total error ratio')
        for i,lst in sorted(gates['by_control'].items()):
            show([NAMES[int(i)-1],bounds([v['saving'] for v in lst],'.3%'),
                  bounds([v['displacement_ratio'] for v in lst],'.6f'),
                  bounds([v['error_ratio'] for v in lst],'.6f')])
    print('\n## Complete movement and error results\n')
    print('Each set counted once. Framed bytes include inverse indices and headers. '
          'Used fraction is over both scalars of all coding pairs, all fraction is over 622,854,144 words. '
          'Double counts pairs where both changed. Relative error is the Euclidean norm of installed minus '
          'unrounded divided by the norm of the intended update. Rounding multiple divides that error by '
          'ordinary binary16 rounding error. Spare is the minimum free bytes per strip.')
    head('Arm','Set','Framed','Changes','Per byte','Used fraction','All fraction','Double',
         'Relative error','Rounding multiple','Spare')
    for i,name in enumerate(NAMES,1):
        data=full['outcomes'][str(i)]
        if data['rejected']:
            show([name,'Rejected at '+str(data['index'])]+['—']*9);continue
        for j in (0,7,1,4,8,3,2):
            z=data['rows'][j];m=z['metrics']
            show([name,active(z['mask']),f"{m['framed']:,}",f"{m['moves']:,}",f"{z['per_byte']:.6f}",
                  f"{z['used_rate']:.3%}",f"{z['all_rate']:.3%}",f"{m['two']:,}",
                  f"{z['error_relative_to_update']:.4%}",f"{z['multiple_of_rounding']:.5f}",m['spare']])
    print('\n## Lifecycle\n')
    print('One process, fixed order. Table bytes sum the three numeric arrays for each code. '
          'They exclude the shared software and common interval tables. Seconds include verification. '
          'The component medians are over the ten changes including both base returns and both paths to BC. '
          'They need not sum to the median of the totals.')
    head('Arm','Table bytes','Pin','Extract','Preflight','Write','Check','Median','Max')
    for i,name in enumerate(NAMES,1):
        d=full['outcomes'][str(i)]
        if d['rejected']:continue
        show([name,f"{sum(full['decoders'][name]):,}"]+
             [f"{median(z['split'][k] for z in d['rows']):.2f}" for k in ['pin','extract','preflight','write','check']]+
             [f"{d['median']:.2f}",f"{d['maximum']:.2f}"])
    print('\nCheckpoint streaming and conversion took {:.2f} s. Acquisition and preparation of factors and tables '
          'took {:.2f} s. Total wall time was {:.2f} s. Peak process RSS was {:,} bytes, including the current '
          'projections, libraries and working arrays. Platform {}, NumPy {}, PyTorch {}.'.format(
              info['fetch_s'],info['prepare_s'],full['elapsed'],full['peak'],info['machine'],info['numpy'],info['torch']))
    print('\nThe reference implementation counts full preparation, reconstruction and verification. '
          'It does not time a forward pass or test decisions.')
if __name__=='__main__':
    report(json.loads(Path('verdict.json').read_bytes()),json.loads(Path('measured/input.json').read_bytes()))
