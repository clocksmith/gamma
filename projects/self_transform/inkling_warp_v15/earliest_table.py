"""Compare categories of first error, rather than counting the entire wrong suffix."""
from desks import DESKS
from desk_report import verified
from recount import RAW,read
from collections import Counter
import sys


def recount(path):
    assert __debug__
    data=read(path)
    cols='exact syntax action omission insertion role both long short span'.split()
    print('# First disagreement with the required call\n')
    print('| Source | Method | '+' | '.join(cols)+' |')
    print('|---|---|'+'---:|'*len(cols))
    for k,group in data.items():
        arms=[d+'_'+m for d in DESKS for m in group]
        _,old=verified(k,arms)
        for m,cases in group.items():
            table={q['case']:q for d in DESKS for q in old[d+'_'+m]}
            assert cases.keys()==table.keys() and len(table)==128
            for key,step in cases.items():
                r=table[key]
                assert r['exact']==(step=='exact') and r['valid']==(step!='syntax')
                if step!='syntax':assert r['action']==(step!='action')
            c=Counter(cases.values())
            assert set(c)<=set(cols)
            print('|',k,'|',m,'|',' | '.join(str(c[i]) for i in cols),'|')
    print('\nSyntax includes malformed or unfinished answers. Compare operation first, then each field in order.')
    print('An exact later match counts as an omission or insertion before checking for different roles and spans.')
    print('Role means the value matches. Both means the role and value differ. Long and short are strict prefix differences.')
    print('Span means the right role with another value. Every answer appears in one column.')


if __name__=='__main__':
    recount(RAW/sys.argv[1])
