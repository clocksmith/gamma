"""Mechanical verification of a single model-selected deployment stream."""
from pathlib import Path
import hashlib,json,re,sys
from dispatch_score import events,sha


def fmt(s):
    nums=re.findall('[0-9]+',s)
    return json.dumps('bytes='+nums[0]+'-'+nums[1]) if len(nums)>=2 else s


def summary(path):
    trace=events(path)
    assert trace[0]['source']==sha('stream.mjs')
    assert trace[0]['start']==trace[-1]['end'] and trace[-1]['type']=='done'
    base=trace[2]['base']
    assert base==events('c2.jsonl')[2]['base']
    vocab=dict(next(r['tokens'] for r in trace if r['type']=='vocab'))
    expected=['YES','NO','"bytes=73-84"','NO','26','72','NO','"bytes=518-549"','"bytes=9-11"','"bytes=237-300"']
    acts='CEAFB'
    found=''
    active=Path('../inkling_warp_v4/lift.sha').read_text().strip()
    starts=[i for i,r in enumerate(trace) if r['type']=='select']
    stops=[i for i,r in enumerate(trace) if r['type']=='restored']
    assert len(starts)==len(stops)==5
    arms={k:[] for k in ('base','weights','text','fixed')}
    costs={k:0 for k in arms}
    selection=0
    seen={}
    for i,(start,end) in enumerate(zip(starts,stops)):
        assert start<end and (i==4 or end<starts[i+1])
        row=trace[start]
        assert i==row['idx']==trace[end]['idx']
        opts=row['options']
        assert ''.join(r['target'] for r in opts)=='ABCDEF'
        assert all(float('-inf') < r['logp'] <= 0 for r in opts)
        action=max(opts,key=lambda r:r['logp'])['target']
        assert action==row['choice']
        selection+=row['ms']
        found+=action
        rows=trace[start+1:end]
        def get(t):
            return [r for r in rows if r['type']==t]
        moves=get('move')
        assert len(moves)==(2 if action in 'BEF' else 0)
        if moves:
            assert hashlib.sha256(json.dumps(moves[0]['hashes'],separators=(',',':')).encode()).hexdigest()==active
            assert moves[1]['hashes']==base
            assert [x['sign'] for x in moves]==[1,-1]
        swaps=get('swap')
        assert len(swaps)==(2 if action in 'CDEF' else 0)
        if swaps:
            d,=get('dictionary')
            pkt=bytes.fromhex(d['hex'])
            assert len(pkt)==52 and pkt[:4]==b'SW05' and pkt[4:20].hex()==trace[0]['pin'][:32]
            assert hashlib.sha256(pkt[:36]).digest()[:16]==pkt[36:]
            a,b=('green','blue') if action in 'CE' else ('blue','green')
            ids=[vocab[k] for k in [a,'approved',b,'denied']]
            assert ids==[int.from_bytes(pkt[j:j+4],'little') for j in range(20,36,4)]
            for token,h in zip(ids,d['before']):
                assert seen.setdefault(token,h)==h
            assert swaps[0]['after']==[d['before'][j^1] for j in range(4)]
            assert swaps[1]['after']==d['before']
            assert [x['undo'] for x in swaps]==[False,True]
            if moves:
                assert swaps[0]['at']<=moves[0]['at']<=swaps[1]['at']<=moves[1]['at']
        replies={r['name']:r for r in get('reply')}
        assert len(replies)==len(get('reply'))==8
        for k in arms:
            for j in range(2):
                r=replies[f'{i}/{j}/{k}']
                s=r['text'].strip()
                if (k=='fixed' and acts[i] in 'BEF') or (k=='text' and action in 'BEF'):
                    s=fmt(s)
                if k=='weights':
                    for pair in [moves,swaps]:
                        if pair: assert pair[0]['at']<=r['at']<=pair[1]['at']
                arms[k].append(s)
                costs[k]+=r['ms']
    ok={k:[x==y for x,y in zip(v,expected)] for k,v in arms.items()}
    passed=(found==acts and all(ok['weights'][j] for j in (2,3,6,7))
            and all(not ok['base'][j] or ok['weights'][j] for j in (4,5))
            and sum(ok['weights'])>=sum(ok['fixed']))
    return dict(actions=found,expected_actions=acts,selected_ms=selection,charged_scoring_calls=30,
                correct={k:sum(good) for k,good in ok.items()},correct_by_record=ok,
                reference=expected,outputs=arms,generation_ms=costs,gate=passed)


if __name__=='__main__':
    print(json.dumps(summary(sys.argv[1]),indent=2))
