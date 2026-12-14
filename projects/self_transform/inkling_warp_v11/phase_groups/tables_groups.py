"""Recount group coverage, optimum costs and all exposed state prices."""
import json
from pathlib import Path


def read(n):return json.loads(Path(n).read_bytes())
def row(*v):print('| '+' | '.join(str(x) for x in v)+' |')
def head(*v):
    print()
    row(*v)
    row(*(['---']*len(v)))
def two(a):return ' / '.join(f'{x:,}' for x in a)
def money(n):return f'{n/16:,.4f}'.rstrip('0').rstrip('.')


if __name__=='__main__':
    e=read('extensions.json')
    x=read('enumeration.json')
    v=read('verdict.json')
    p=read('physical.json')
    print('# Independent coordinate products into a group of order sixteen\n')
    print('Every extension row has a checked isomorphism to a representative. '
          'Indices start at zero. Groups 0–5 use the previous numbering. '
          'The others appear as new types in the index-two construction.')
    head('Order','Extensions','Distinct groups')
    for a in e:row(a['order'],len(a['from_parent']),len(a['tables']))
    print('\n## Label cost over all four-bit commands\n')
    print('U counts each physical starting point once. M doubles the multiplicity of the middle '
          'position on each ternary axis. Entries are U / M. The table reports exact sums, '
          'minimized separately. All choices must work from every starting point.')
    head('Ternary axes','Joint','Power','Independent functions','Product profiles','New vs six','Point minimum by number of centers')
    for y,z in zip(v['uniform'],x['profiles']):
        row(y['t'],two(y['joint']),two(y['powers']['best']),two(y['free']['best']),
            z['growth'][-1],z['growth'][-1]-z['growth'][5],', '.join(map(str,z['pointwise'])))
    print('\n## Coverage of the product comparison\n')
    print('The center column gives the size of the group center. Orders count elements of '
          'orders 1, 2, 4, 8 and 16. Each remaining column gives the best independent-function '
          'score and the final one the best cost at the all-middle starting point.')
    head('Group','Center','Orders','Two','Three','Four','All middle')
    for j,(a,g) in enumerate(zip(e[-1]['shapes'],x['groups'])):
        counts=', '.join(str(a['orders'].get(str(u),0)) for u in (1,2,4,8,16))
        row(j,a['center'],counts,*(two(g['shapes'][str(k)]['1']['best']) for k in (2,3,4)),
            x['profiles'][-1]['middle'][j])
    if p['eligible']:
        print('\n## Exact mean number of physical changes across the sixteen shifts\n')
        print('Each fixed product is optimized per state and shape. Free choice allows a different '
              'product per starting address at no cost. Both include the commands for each header and local inverse. '
              'A positive difference means the joint code uses fewer changes.')
        head('State','Profiles','Joint','Fixed product','Free choice','Difference vs fixed','Difference vs free')
        for r in p['rows']:
            tag=''.join(c for j,c in enumerate('ABCD') if 1<<j & r['mask'])
            row(tag,', '.join(map(str,r['profiles'])),*(money(r[k]) for k in (
                  'phase','single','free','diff_single','diff_free')))
