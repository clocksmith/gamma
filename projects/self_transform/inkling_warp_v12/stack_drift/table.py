"""Report all trajectories, including both ways of multiplying the memory budget."""
from audit import read,ARMS

v=read('audit.json')['controls']
print('# Error carried between changes')
print()
print('The same 21,233,664 weights see 100 changes. A state counts only if every word at all three sites agrees. '
      'The last column counts what would still be wrong if the final buffer were exported to BF16. '
      'The two idle variants actually perform that export and re-expand on each of the ten returns.')
print()
print('| Rule | Correct states | First mismatch | Exact removals / 6 | Correct returns / 10 | Final wrong words | Wrong after BF16 export |')
print('|:--|--:|--:|--:|--:|--:|--:|')
for k in ARMS:
    q=v[k]
    print('| {} | {} | {} | {} | {} | {:,} | {:,} |'.format(k,q['hits'],q['first_miss'] or 'none',q['clean'],q['exacts'],q['final'],q['exports'][-1]))
print()
print('All 12 methods match the first installation of H. Every ordinary rule misses all six removals HCV → CV. '
      'FP32 repair is compared with its own direct image, which intentionally differs from ordinary addition at some coordinates. '
      'There is no comparison of task performance here.')
print()
print('## Difference from direct installation')
print()
print('| Rule | Live bytes | Largest mismatch count | Peak absolute error | Peak error on return |')
print('|:--|--:|--:|--:|--:|')
for k in ARMS:
    q=v[k]
    print('| {} | {:,} | {:,} | {:.6g} | {:.6g} |'.format(k,q['live_bytes'],q['max_different'],q['max_error'],q['max_idle']))
print()
print('## Original word mismatches at returns')
print()
print('| Rule | '+' | '.join(str(i*10) for i in range(1,11))+' |')
print('|:--|'+'--:|'*10)
for k in ARMS:
    print('| '+k+' | '+' | '.join(f'{n:,}' for n in v[k]['returns'])+' |')
print()
print('The comparison counts signed zeros as different words even when they contribute zero numerical error. '
      'All counts refer to correlated exposures to the same weights.')
