"""Independent tally from response text and the original physical Inkling choices."""
import json
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile
from itertools import product
from collections import Counter

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from chronology import packed,order
from paired import compare
from score import read


def recount(keyfile):
    assert sha256(keyfile.read_bytes()).hexdigest()=='1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779'
    truth=read(keyfile)
    rows=order()
    forms={f' {a}\n2. {b}':str(int(a=='Yes'))+str(int(b=='Yes')) for a,b in product(('Yes','No'),repeat=2)}
    def load(f,name):
        return [json.loads(r) for r in f.read(name).splitlines()]
    sources={}
    with ZipFile(ROOT/'giant/larger-160.zip') as z:
        votes=load(z,'events.jsonl')
        audit=json.loads(z.read('audit.json'))
        for arm in ('plain','examples'):
            values=[e for e in votes if e['event']=='decision' and e['arm']==arm]
            assert [v['i'] for v in values]==list(range(320,480))
            actual={}
            for r in values:
                i=r['i']
                j=rows[i][1]
                wanted=[k for k in range(320) if rows[k][1]==j] if arm=='examples' else []
                assert r['examples']==wanted and len(wanted) in (0,16)
                actual[rows[i][2]]=forms[r['answer']]
            assert actual==audit['replies'][arm]
            sources['qwen_'+arm]=actual
    for name in ('plain','retrieve','cache'):
        with ZipFile(ROOT/'receipts/queues'/(name+'.zip')) as z:
            lines=load(z,'stream/events.jsonl')
            records=[e for e in lines if e['event']=='predicted' and not e['repeat']]
            assert [v['i'] for v in records]==list(range(480))
            decisions={}
            for i,q in enumerate(records[320:],320):
                assert q['job']==rows[i][1]
                decisions[rows[i][2]]=''.join(str(int(t['scores'][1]>t['scores'][0])) for t in q['fields'])
            sources['inkling_'+name]=decisions
    ratings={}
    for arm,votes in sources.items():
        assert set(votes)==set(truth)
        good=Counter(k[:3] for k in truth if votes[k]==truth[k])
        for k in truth:good[k[:3]]+=0
        ratings[arm]=dict(jobs=good,joint=sum(good.values()),first=sum(votes[k][0]==v[0] for k,v in truth.items()),
                          second=sum(votes[k][1]==v[1] for k,v in truth.items()))
    links={a:{b:compare(v,u,truth) for b,u in sources.items() if b!=a} for a,v in sources.items()}
    return dict(scores=ratings,results=links)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    q=recount(Path(sys.argv[1]))
    with Path(sys.argv[2]).open('xb') as f:f.write(packed(q))
    print({k:v['joint'] for k,v in q['scores'].items()})
    for name in ('qwen_plain','qwen_examples'):
        print(name,'to inkling_cache',{k:v for k,v in q['results'][name]['inkling_cache'].items() if type(v)==int})
