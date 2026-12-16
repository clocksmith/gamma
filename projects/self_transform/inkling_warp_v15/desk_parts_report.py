"""Reconstruct the limits of relabeling intact field lists from three ordinary policies."""
import sys
from desk_report import verified
from desks import DESKS,METHODS
from recount import RAW,read


def report(label):
    arms=[d+'_'+m for d in DESKS for m in METHODS]
    _,g=verified(label,arms)
    ext=read(RAW/(label+'.parts.json'))
    assert [x['arm'] for x in ext]==arms
    by={m:{} for m in METHODS}
    for x in ext:
        a=x['arm']
        d,m=a.split('_')
        assert set(x['extra'])=={q['case'] for q in g[a]}
        for q in g[a]:
            i=q['case']
            e=x['extra'][i]
            assert sorted(e)==['bag','length','names','values'] and all(type(x)==bool for x in e.values())
            assert q['fields']==(e['names'] and e['values'])
            assert not e['values'] or e['bag']
            assert not (e['bag'] or e['names']) or e['length']
            assert not e['length'] or q['valid']
            assert i not in by[m]
            by[m][i]={**q,**e,'desk':d}
    assert all(len(v)==128 and v.keys()==by['catalog'].keys() for v in by.values())
    print('# What can a perfect renaming of the answers repair?\n')
    print('| Policy | Valid | Right action | Arity | Names | Values | Values unordered | Fields | Complete | Right action, wrong fields |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for m,data in by.items():
        total=lambda k:sum(q[k] for q in data.values())
        metrics=[total(k) for k in ['valid','action','length','names','values','bag','fields','exact']]
        print('|',m,'|',' | '.join(map(str,metrics)),'|',total('action')-total('exact'),'|')
    print('\n| Domain | Cases | Any complete | Any fields | Any values | Unordered only | Right count only | Wrong count or invalid |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|')
    for d in (*DESKS,'all'):
        each=[i for i,q in by['catalog'].items() if d=='all' or q['desk']==d]
        assert len(each)==(128 if d=='all' else 4*len(DESKS[d].split()))
        any_count=lambda k:sum(any(v[i][k] for v in by.values()) for i in each)
        a,f,v,b,c=[any_count(k) for k in ['exact','fields','values','bag','length']]
        assert a<=f<=v<=b<=c<=len(each)
        print('|',d,'|',' | '.join(map(str,[len(each),a,f,v,b-v,c-b,len(each)-c])),'|')
    print('\nThe policy scores for field count, names and values require a complete valid call. Names and values count exact ordered lists, irrespective of action.')
    print('The lower table grants a different, answer-aware choice for each case. Its last three columns partition the misses on ordered values.')


if __name__=='__main__':
    report(sys.argv[1])
