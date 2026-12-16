"""Check the existing open word and prompt-boundary states and measure support."""
from hashlib import sha256
from pathlib import Path
import json
import sys
from desks import INPUT,inputs,key

SOURCE='9be40f0d719b3a8f49535fd9a2c924324cdb2a40a8fc6af8db5a78dca9ce981f'
FILE='707d1840221cf4a864c416701a7ca7eab65b427fa89d538d7d66b98c53b70aff'


def states(folder,features):
    import numpy as np
    xs=json.loads((folder/'slot-inputs.json').read_bytes())
    meta=(features/'features.json').read_bytes()
    data=(features/'features.f32').read_bytes()
    sha=lambda b:sha256(b).hexdigest()
    assert sha(meta)==SOURCE and sha(data)==FILE
    info=json.loads(meta)
    assert key(xs)==INPUT==info['inputs']
    by_case={}
    for split in ['fit','dev']:
        q=info['batches'][split]
        block,data=data[:q['raw']],data[q['raw']:]
        assert sha(block)==q['sha']
        requests={r['case']:r for r in xs[split]}
        assert len(requests)==len(xs[split]) and requests.keys()==q['calls'].keys()
        expected=np.frombuffer(block,dtype='<f4').reshape(*q['shape'])
        assert expected.shape[1]==2304 and np.isfinite(expected).all()
        for batch in q['batches']:
            count=batch['positions']
            matrix,expected=expected[:count],expected[count:]
            assert sha(memoryview(matrix).cast('B'))==batch['sha']
            ids=batch['keys']
            assert key([requests[k]['ids'] for k in ids])==batch['ids']
            for c in ids:
                a=q['calls'][c]
                r=requests[c]
                assert c not in by_case and a==sorted(set(a)) and len(a)==len(r['text'].split())
                assert min(a)>=0 and max(a)<len(r['ids'])-1
                by_case[c],matrix=matrix[:1+len(a)],matrix[1+len(a):]
                assert len(by_case[c])==1+len(a)
            assert not len(matrix)
        assert not len(expected)
    assert len(by_case)==384 and not data
    return by_case


def support(tr,tests):
    allfields={k for r in tr for k,v in r['args']}
    pairs={(r['action'],k) for r in tr for k,v in r['args']}
    seq={tuple(k for k,v in r['args']) for r in tr}
    return [int(all(k in allfields for k,v in t['args'])) for t in tests],[
        int(all((t['action'],k) in pairs for k,v in t['args'])) for t in tests],[
        int(tuple(k for k,v in t['args']) in seq) for t in tests]


def coverage(folder):
    tasks=list(inputs(folder))
    tests=json.loads((folder/'slot-judge.json').read_bytes())['dev']
    ref={t['case']:t for t in tests}
    combined=[t for d,f,v,q in tasks for t in f]
    rows=[]
    for d,f,v,dev in tasks:
        g=[ref[q['case']] for q in dev]
        assert all(all(a in q['text'] for _,a in t['args']) for q,t in zip(dev,g,strict=True))
        a,b,c=support(f,g)
        globalfields=support(combined,g)[0]
        rows.append(dict(desk=d,n=len(g),desk_fields=sum(a),action_fields=sum(b),
                         desk_order=sum(c),global_fields=sum(globalfields),
                         visible=[key(q['case']) for q,ok in zip(dev,a) if ok]))
    return rows


if __name__=='__main__':
    print(json.dumps(coverage(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
