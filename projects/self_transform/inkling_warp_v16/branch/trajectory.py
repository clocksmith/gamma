"""Compare proposals made before each feedback event. Never reuse an outcome as its own training label."""
from pathlib import Path
from zipfile import ZipFile
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from chronology import order,digest,packed
from score import read


def study(queues,branch,truth):
    assert digest(truth.read_bytes())=='1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779'
    labels=read(truth)
    indices=order()
    assert len(indices)==480 and [v[0] for v in indices]==[i//20 for i in range(480)]
    votes={}
    pins={}
    for name in ['plain','retrieve','cache','adjusted']:
        file=branch if name=='adjusted' else queues/(name+'.zip')
        pins[name]=digest(file.read_bytes())
        with ZipFile(file) as z:
            prefix='' if name=='adjusted' else 'stream/'
            rows=list(map(json.loads,z.read(prefix+'events.jsonl').splitlines()))
        outcomes=[r for r in rows if r['event'] in ['predicted','observed','settled','feedback']]
        assert len(outcomes)==4*500
        answers=[]
        for i,(t,j,item) in enumerate(indices):
            assert t==i//20
            attempt=outcomes[i*4:i*4+4]
            assert [x['event'] for x in attempt]==['predicted','observed','settled','feedback']
            assert all(a['at']<=b['at'] for a,b in zip(attempt,attempt[1:]))
            p,_,s,f=attempt
            assert p['i']==i==s['context']['i']==f['i'] and p['job']==j
            assert not p['repeat'] and not f['repeat']
            if i<320:
                assert f['label'] in ('00','01','10','11')
                assert labels.setdefault(item,f['label'])==f['label']
            else:assert f['label'] is None
            raw=''.join(row['chosen'] for row in p['fields'])
            if name=='adjusted':
                correction=p['proposed']['small']
                assert correction['base']==votes['cache'][i]==raw
                assert correction['steps']==min(t,16)
                answers.append(correction['prediction'])
            else:answers.append(raw)
        votes[name]=answers
    assert len(labels)==480
    def group(ids):
        result={}
        for name,records in votes.items():
            right=sum(records[i]==labels[indices[i][2]] for i in ids)
            base=votes['plain']
            fixed=sum(records[i]==labels[indices[i][2]]!=base[i] for i in ids)
            lost=sum(records[i]!=labels[indices[i][2]]==base[i] for i in ids)
            assert right-fixed+lost==sum(base[i]==labels[indices[i][2]] for i in ids)
            result[name]=dict(exact=right,gained=fixed,lost=lost)
        return dict(n=len(ids),arms=result)
    windows=[(0,1),(1,4),(4,8),(8,12),(12,16),(0,16),(16,24),(0,24)]
    result={f'{a}-{b}':group(range(20*a,20*b)) for a,b in windows}
    jobs={}
    for j in sorted({j for _,j,_ in indices}):
        jobs[j]={f'{a}-{b}':group([i for i,(u,k,_) in enumerate(indices) if k==j and a<=u<b])
                 for a,b in [(0,16),(16,24),(0,24)]}
    return dict(archives=pins,windows=result,jobs=jobs)


if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    q,run,key,out=map(Path,sys.argv[1:])
    result=study(q,run,key)
    for interval,x in result['windows'].items():
        print(interval,x['n'],*[r['exact'] for r in x['arms'].values()])
    with out.open('xb') as f:f.write(packed(result))
