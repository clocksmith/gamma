"""Summarize physical placement and the exact convention averages only."""
import json
from pathlib import Path


def read(p):return json.loads(Path(p).read_bytes())


def fmt(v):return f'{v:,}'
def shifts(v):return f'{v/16:,.4f}'.rstrip('0').rstrip('.')
def mask(n):return ''.join(a for k,a in enumerate('ABCD') if 1<<k&n)
def line(*r):print('| '+' | '.join(map(str,r))+' |')
def head(*r):
    print()
    line(*r)
    line(*(['---']*len(r)))


def main():
    g=read('verdict.json')
    r=read('observed/inventory.json')
    print('# How much room remains at one bit per coordinate?')
    print('\nThe library of {} bytes contains all four sets of factors in every row. '
          'Letters A through D denote published releases 1, 2, 6 and 9. '
          'The extra space in each state pays for 542,640 bytes of headers and the exact index of each starting strip. '
          'The actual number of available bytes uses whole bytes and the fixed pairing rules.'.format(fmt(g['length'])))
    print('\nEqual fails counts the strips unable to hold their share under allocation by weight count. '
          'Remaining counts all usable bytes after subtracting all charges. Proportional means allocating the '
          'library in proportion to each strip’s remaining space after the local index and header.')
    head('Active','Usable','Origin bytes','Library + index + headers','Remaining','Equal fails','Proportional')
    for s in g['rows']:
        line(mask(s['state']),fmt(s['groups']//2),fmt(s['origin']),fmt(s['allocated']),fmt(s['spare']),
             fmt(s['equal_fails']),'Pass' if s['pass_size'] else 'Fail')
    print('\n## Movements from ordinary binary16\n')
    print('Exact mean number of changed words over all sixteen shifts of the commanded digits. '
          'Positive savings favor the fixed joint table. Per-shape choice lets the group method optimize its '
          'decoder by active state and number of ternary axes. Per-point choice gives the group method a '
          'separate decoder at each physical start for free. The latter is a bound. Neither computation '
          'requires a statistical independence assumption about the messages.')
    head('Active','Parity','Per shape','Per point','Joint','Saved vs shape','Saved vs point')
    for s in g['rows']:
        line(mask(s['state']),*([shifts(s[k]) for k in ('parity','group','free','phase','saved_group','saved_free')]
            if s['pass_size'] else ['Not placeable']+['—']*5))
    for k,desc in [('all_fit','Every proportional allocation fits'),('equal_fit','Every equal allocation fits'),
                   ('pass_group','At least one million fewer changes in every state against the single-table choice'),
                   ('pass_free','At least one million fewer changes in every state against the per-point choice')]:
        print('\n* **{}** — {}'.format('Yes' if g[k] else 'No',desc))
    print('\n### Computation\n')
    print('One low-priority CPU worker on {} with NumPy {} and PyTorch {}. '
          'Source acquisition and conversion took {:.2f} s, obtaining all factor bytes and rebuilding '
          'the four programs took {:.2f} s, the entire audit took {:.2f} s and peak RSS was {} bytes. '
          'These are offline costs. No installation, generation or latency measurement occurred.'.format(
          r['platform'],r['numpy'],r['torch'],r['fetch_s'],r['prepare_s'],r['elapsed_s'],fmt(r['rss'])))

if __name__=='__main__':main()
