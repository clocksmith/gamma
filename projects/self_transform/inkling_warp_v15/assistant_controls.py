"""Give the conventional control all previously recorded action and ordered field predictors."""
from itertools import product
from collections import defaultdict

from desks import DESKS,METHODS
from desk_full import alternatives
from desk_pairs import outcomes
from desk_report import verified
from lex_report import check
from recount import read,RAW,require


def combined():
    d,m=alternatives(verified('desk01',[a+'_'+b for a,b in product(DESKS,METHODS)])[1])
    def include(name,records):
        require(name not in m and len(records)==len(d)==128 and {x[0] for x in records}==d.keys(),'panel')
        require(all(z[i] in (0,1) for z in records for i in (1,2)),'grade')
        m[name]=tuple({z[0] for z in records if z[j]} for j in (1,2))
    for z in read(RAW/'read_grade.json')+read(RAW/'ranges.json'):
        name='block'+str(z.get('depth',48))+('-linked' if z['link'] else '-free')
        include(name,z['rows'])
    pending=defaultdict(list)
    for row in read(RAW/'taps.json'):
        pending['direct-'+row['rule']].extend(row['grades'])
    for q,(digest,grades) in zip(check('lex01'),read(RAW/'lex01.scores.json'),strict=True):
        require(q['packet']==digest,'packet')
        pending['basis-'+q['rule']].extend(grades)
    for name,records in pending.items():
        include(name,records)
    require(len(m)==73,'methods')
    return d,m


def compare():
    d,m=combined()
    original=set.intersection(*m['near'])
    short=set.intersection(*m['block6-linked'])
    require(len(short)==61 and len(original)==59,'control counts')
    best=outcomes(d,m)
    left,right=best['action'],best['fields']
    use=m[left][0]&m[right][1]
    print('# Strongest fixed sources for a complete assistant call')
    print(f'\n{len(m)} methods, {len(m)**2:,} ordered pairs. The global combination takes actions from '
          f'{left} and complete field lists from {right}. Gains and losses compare with the linked six-block readout.')
    print('\n| Domain | Cases | Single | Global | Won | Lost | Local best | Action source | Fields source | Any single | Any pair |')
    print('|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|')
    for desk in (*DESKS,'all'):
        ids={i for i,v in d.items() if desk=='all' or desk==v}
        r=outcomes(d,m,desk)
        vals=[desk,len(ids),r['one'],len(ids&use),len(ids&(use-short)),len(ids&(short-use)),
              r['pair'],r['action'],r['fields'],r['any_one'],r['any_pair']]
        require(len(ids)==r['n'] and r['pair']>=len(ids&use) and r['any_pair']>=r['pair'],'partitions')
        print('|',' | '.join(map(str,vals)),'|')
    print(f'\nRelative to retrieval alone the combination gains {len(use-original)} calls and loses {len(original-use)}.')
    print(f'Ten percentage points above its total require at least {len(use)+13} complete calls here.')
    print('The choices used development answers. The last two columns additionally choose per request.')


if __name__=='__main__':
    compare()
