"""Render the independently checked measurements, using only fit records."""
from pathlib import Path
from roles import read, ROLES

def table(columns,rows):
    print()
    print('| '+' | '.join(columns)+' |')
    print('|'+'|'.join(['---']+['---:']*(len(columns)-1))+'|')
    for row in rows:print('| '+' | '.join(str(x) for x in row)+' |')

v=read(Path(__file__).with_name('verdict.json'))
runs=v['results']
order=('base','r4','r32')
print('# What accounted for the largest gradients?')
print()
print('These are 256 fitting requests and 3,611 target tokens at frozen weights. '
      'The [development scores](../slot_calls/RANKS.md) measure complete generations separately.')
print()
b,f=runs['base'],runs['r4']
print('At the base, pure delimiters and stop contributed %.1f%% of the signed projection onto the leading four directions per site. '
      'They contributed more than half at %d of three sites. The [predeclared majority test](PLAN.md) %s.'%
      (100*b['share'],len(v['sites_dominant']),'passed' if v['dominant'] else 'failed'))
print()
print('The leading four directions captured %.1f%% of total squared gradient norm before fitting and %.1f%% after rank four. '
      'The drop reached 15 percentage points at %d of three sites. The joint flattening test %s.'%
      (100*b['top4'],100*f['top4'],len(v['sites_flattened']),'passed' if v['flattened'] else 'failed'))
print()
print('Signed contributions sum to one and can be negative. Each layer is truncated independently. '
      'Joint contributions use sums across layers before division. All visits of a shared layer contribute to its gradient.')
table(['Weights','Correct tokens','Mean loss','Syntax contribution','Content contribution','Top 4 energy'],
      ([k,r['hits'],f"{r['loss']:.5f}",f"{r['share']:.5f}",f"{1-r['share']:.5f}",f"{r['top4']:.5f}"] for k in order for r in (runs[k],)))
print('\n## Fit accuracy and mean token loss')
def cell(q):return f"{q['hits']}/{q['n']}, {q['nll']:.4f}" if q['n'] else 'No tokens'
table(['Role','Base','Rank 4','Rank 32'],([role]+[cell(runs[k]['groups'][role]) for k in order] for role in ROLES))
print('\nTokens that span multiple roles count as content. A correct token uses the supplied preceding tokens.')
print('\n## Projection of syntax and content onto the leading four directions')
rows=[(k,i,runs[k]['sites'][str(i)]) for k in order for i in (11,17,23)]
table(['Weights','Layer','Syntax','Content','Cosine between gradients'],
      ([k,i,f"{r['share']:.5f}",f"{1-r['share']:.5f}",f"{r['cosine']:.5f}"] for k,i,r in rows))
print('\n## Squared singular values and norms')
print('\nThe participation ratio is the reciprocal sum of squared energy fractions over the entire spectrum.')
table(['Weights','Layer','Gradient','Norm','Top 4 energy','Top 32 energy','Participation ratio'],
      ([k,i,t,f"{p['norm']:.6g}",f"{p['rank4']:.5f}",f"{p['rank32']:.5f}",f"{p['participation']:.3f}"]
       for k,i,r in rows for t in ('whole','syntax','content') for p in (r['parts'][t],)))
print('\nRun `bash verify.sh` here to reproduce the tables and both decisions from the archived measurements. '
      'A broad spectrum alone cannot establish a behavioral advantage for a weight edit.')
