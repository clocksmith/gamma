"""Independent aggregation, including the penalty for reading the wrong file."""
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import statistics

MODES=('typed','first','revised')


def digest(rows):
    return sha256(json.dumps(rows,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()


def checked(label,n):
    inputs=json.loads(Path(label+'.inputs').read_bytes())
    assert len(inputs)==n and len(set(q[0] for q in inputs))==n
    ids=[sha256(q[0].encode()).hexdigest() for q in inputs]
    groups=['missing' if q[2] is None else 'same' if q[3] else 'changed' for q in inputs]
    assert Counter(groups)=={k:n//3 for k in ('missing','same','changed')}
    rows=[]
    clocks=[]
    for j in [1,2]:
        data=json.loads(Path(f'receipts/{label}.{j}.json').read_bytes())
        assert data['input']==digest(inputs)
        assert [k[1] for k in data['versions']]==[
            'c04ab6e6fdb76c5ecd8b533556292ed986431007caacb0157393a9ead9a26c54',
            '6cc9c17b15b8b4d273c53e01040ac42d140928bf10b7c4218dacb27350b4ffca']
        times={k:[] for k in MODES}
        for uid,group,r in zip(ids,groups,data['events'],strict=True):
            assert (r['id'],r['group'])==(uid,group)
            for k in MODES:
                checks=r[k]
                assert [q['v'] for q in checks]==[0,1,0]
                for m,q in enumerate(checks):
                    assert q['ok']==(q['output']==r['typed'][m]['output']) and len(q['output'])==64
                    assert type(q['wrongRead'])==type(q['wrongStop'])==bool
                    assert not q['ok'] or not(q['wrongRead'] or q['wrongStop'])
                    w=q.pop('ms')
                    assert math.isfinite(w) and w>=0
                    times[k].append(w)
                assert checks[0]==checks[2]
            assert all(q['ok'] for q in r['typed'])
        rows.append(data['events'])
        clocks.append(times)
    assert rows[0]==rows[1]
    return rows[0],clocks


def report():
    print('# Reploid Grep version switch in a simulated filesystem')
    print('\nEach complete sequence requires the original answer, the changed answer and the original after removal.')
    print('\n| Set | Policy | Changed | Same | Missing | All sequences | Wrong reads | Wrong stops | Median ms 1 | Median ms 2 |')
    print('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    known=set()
    for n,label in ((18,'scope'),(36,'search')):
        rows,clock=checked(label,n)
        assert not known.intersection(q['id'] for q in rows)
        known.update(q['id'] for q in rows)
        for k in MODES:
            cases=[q for q in rows if all(z['ok'] for z in q[k])]
            stats=[f"{sum(q['group']==g for q in cases)}/{n//3}" for g in ('changed','same','missing')]
            wrong=[sum(any(z[m] for z in q[k]) for q in rows) for m in ('wrongRead','wrongStop')]
            med=[f"{statistics.median(c[k]):.5f}" for c in clock]
            print('|',' | '.join(map(str,[label,k,*stats,f'{len(cases)}/{n}',*wrong,*med])),'|')
    print('\nNumbers of requests with a failed step, one-based in each source file')
    for n,label in ((18,'scope'),(36,'search')):
        rows,_=checked(label,n)
        for mode in ('first','revised'):
            fail=[i for i,q in enumerate(rows,1) if not all(z['ok'] for z in q[mode])]
            print(f"\n* {label}, {mode} — "+(', '.join(map(str,fail)) or 'none'))
    print('\nTimings cover individual local calls and their result hashes. No model or chat processing is included.')


if __name__=='__main__':
    report()
