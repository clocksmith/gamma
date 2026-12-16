"""Replay the split and open decisions from hashed correctness records."""
from assistant_controls import combined
from desk_report import verified
from desk_pairs import outcomes
from desks import DESKS
from recount import RAW,read


def valid(marks):
    assert len({r[0] for r in marks})==len(marks)
    assert all(r[1] in DESKS and set(r[2:6])<={0,1} and r[5]==r[2]*r[4] and r[4]<=r[3] and
               len(r[-1])==64 for r in marks)
    return [sum(r[i] for r in marks) for i in [2,3,4,5]]


def panel():
    assert __debug__
    domains,methods=combined()
    groups=read(RAW/'delimit.json')['data']
    assert set(groups)=={'early','late','split'}
    for f,x in groups.items():
        v=x['marks']
        valid(v)
        assert {r[0]:r[1] for r in v}==domains
        methods['separate-'+f]=tuple({r[0] for r in v if r[i]} for i in [2,4])
    _,g=verified('calls01',[d+'_shared' for d in DESKS])
    methods['calls01']=tuple({r['case'] for group in g.values() for r in group if r[k]} for k in ['action','fields'])
    return domains,methods


def report():
    domains,m=panel()
    groups=read(RAW/'delimit.json')['data']
    print('# Separating positions from labels on the open 128 calls\n')
    print('| Reader | Array B | Action | Values | Fields | Exact | Versus | Won | Lost | With retrieval action |')
    print('|---|---:|---:|---:|---:|---:|---|---:|---:|---:|')
    for f,b in [('early',6),('late',48),('split',6)]:
        results=groups[f]
        u,v=m['separate-'+f]
        other=set.intersection(*m['block'+str(b)+'-linked'])
        print('|',f,'|',results['dense'],'|',' | '.join(map(str,valid(results['marks']))),
              '|',b,'|',len((u&v)-other),'|',len(other-(u&v)),'|',len(v&m['near'][0]),'|')
    best=outcomes(domains,m)
    print(f"\nStrongest fixed pair among {len(m)} sources has {best['pair']} exact calls, "
          f"using {best['action']} actions and {best['fields']} fields. Per-request oracle {best['any_pair']}.")
    u,v=(set.union(*(q[i] for q in m.values())) for i in (0,1))
    assert len(u&v)==best['any_pair']
    print(f"An action is available on {len(u)}, an ordered field list on {len(v)}. "
          f"Missing only the fields on {len(u-v)} and only the action on {len(v-u)}.")
    print('\n## Four fitting folds of 64 calls\n')
    print('| Family | First three | Prior 6 | Prior 48 | Selection fold | Chosen settings |')
    print('|---|---:|---:|---:|---:|---|')
    folds=read(RAW/'delimit-folds.json')
    prior=read(RAW/'read-folds.json')
    search=read(RAW/'delimit-selection.json')
    assert len(folds)==12 and len(prior)==8 and len(search)==96
    for f in ['early','late','split']:
        trials=[x for x in folds if x['family']==f]
        assert [x['fold'] for x in trials]==list(range(4))
        pick=max([s for s in search if s[0]==f],key=lambda s:s[4])
        for j,x in enumerate(trials):
            assert x['rule']==pick[1:4] and len(x['marks'])==64
            assert {i[0] for i in x['marks']}=={i[0] for i in prior[2*j]['marks']}
        a,b=[sum(i[3] for row in prior if row['fold']<3 and row['depth']==d for i in row['marks']) for d in [6,48]]
        hits=[valid(row['marks'])[-1] for row in trials]
        assert hits[-1]==pick[4]
        print('|',f,'|',sum(hits[:3]),'|',a,'|',b,'|',hits[-1],'|',', '.join(map(str,pick[1:4])),'|')


if __name__=='__main__':
    report()
