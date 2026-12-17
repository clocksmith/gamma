"""Compute the expert transfer bill from each existing queue, without extra model calls."""
from pathlib import Path
from zipfile import ZipFile
from statistics import median
import sys
import json

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from chronology import packed,digest


def compare(folder):
    answer={}
    for name in ('plain','cache','retrieve'):
        f=folder/(name+'.zip')
        with ZipFile(f) as z:
            logs=[json.loads(t) for t in z.read('stream/events.jsonl').splitlines()]
        p=[v for v in logs if v['event']=='predicted']
        fwd=[v for v in logs if v['event']=='feedback' and v['stored']]
        assert len(p)==500 and len(fwd)==(320 if name=='cache' else 0)
        assert all(v['i']==t and not v['repeat'] for t,v in enumerate(p[:480]))
        assert all(v['repeat'] for v in p[480:])
        def bill(rows):
            result={}
            if not rows:return None
            for key in ('upload','visits','n','dispatchGroups'):
                values=[x[key] for x in rows]
                assert all(type(n)==int and n>=0 for n in values)
                result[key]=dict(total=sum(values),median=median(values),max=max(values))
            return result
        phases=dict(root=[v for v in logs if v['event'] in ('root','role')],feedback=p[:320],
                    update=[v['stored'] for v in fwd],later=p[320:480],repeat=p[480:])
        answer[name]=dict(sha=digest(f.read_bytes()),phases={k:bill(v) for k,v in phases.items()},
             exposed_bytes=sum(r['upload'] for a in phases.values() for r in a))
    return answer


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    d=compare(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('xb') as f:f.write(packed(d))
    for name,m in d.items():
        print(name,m['phases']['later']['upload'],m['exposed_bytes'])
