"""Recompute device invariants from the archived trace, without model inference."""
import base64, hashlib, json, sys, math, statistics as st
from pathlib import Path

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def records(name):
    return list(map(json.loads,Path(name).read_text().splitlines()))

def times(xs):
    xs=sorted(xs)
    assert all(math.isfinite(v) and v>0 for v in xs)
    return dict(n=len(xs),median=st.median(xs),p90=xs[math.ceil(len(xs)*.9)-1],maximum=max(xs),under20=sum(x<20 for x in xs))

arms=['translation','rotation','sine','sineOnly']
tasks=['schema','policy','time','missing']
cases=json.load(open('cases.json'))
def check(path,full=True):
    rows=records(path)
    by=lambda key:[r for r in rows if r['type']==key]
    def one(k):
        r,=by(k)
        return r
    assert one('open')['source']==digest('study.mjs' if full else 'smoke.mjs')
    assert rows[0]['start']==one('done')['end']
    assert rows[-1]['type']=='done'
    assert one('open')['pin']==records('raw1.jsonl')[0]['pin']
    assert one('projection')['before']=='51e490207c57a547e6e3c4e10857bf19cfc0ac8a200900f00ce7c5de9e92bdd8'
    meta=one('quantized')
    initial=meta['initial']
    assert initial=='54c40975603b20ce5abf9e4cfe6c5dd18c0246018c1c2d813f76f28a52edc752'
    direct=one('direct')
    assert direct['qFull']['scores']==direct['qReplay']['scores'] and direct['diff']<1e-4
    assert direct['calls']>2 and meta['rowBytes']==meta['scaleBytes']==9216
    expected={t+'/'+arm+'/'+str(s) for t in tasks for arm in arms for s in (1,-1)}
    packets=by('packet')
    assert len(packets)==32 and set(p['id'] for p in packets)==expected
    mapping={p['id']:p['installed'] for p in packets}
    assert len(set(mapping.values()))==32
    mapping.update(one('stackOracle')['states'])
    assert len(mapping)==36
    for p in packets:
        b=base64.b64decode(p['packet'],validate=True)
        assert len(b)==500 and b[:4]==b'CL01' and b[4:8]==bytes([23,arms.index(p['arm']),44,1])
        assert b[8:24].hex()==rows[0]['pin'][:32] and b[24:40].hex()==meta['row'][:32]
        assert b[40:48].hex()==digest('sin.bin')[:16] and hashlib.sha256(b[:488]).digest()[:12]==b[488:]
        assert abs(p['relative']-.08)<=.002 and 0<p['changed']<=88*2304
    def state(event,key):
        assert not event['error'] and event['state']==(mapping[key] if key else initial)
        assert event['verifiedMs']>=event['kernelMs']>0
    assert len(by('roundtrip'))==32 and {r['id'] for r in by('roundtrip')}==expected
    for r in by('roundtrip'):
        assert r['id']==r['on']['id']==r['off']['id']
        assert not r['on']['undo'] and r['off']['undo']
        state(r['on'],r['id']);state(r['off'],'')
    summary=dict(initial=initial,quantization=meta,projection_error=direct['diff'],
        installed=times([r['on']['verifiedMs'] for r in by('roundtrip')]),
        reversed=times([r['off']['verifiedMs'] for r in by('roundtrip')]),
        movement=[min(p['relative'] for p in packets),max(p['relative'] for p in packets)])
    if not full:return summary
    assert one('prefixParity')['n']==len(cases)==68
    assert len(by('original'))==len(cases)
    assert one('complete')['initial']==initial and one('complete')['transitions']==100
    assert len(by('parity'))==20 and all(e['direct']['scores']==e['reused']['scores'] and not e['direct']['cached'] and e['reused']['cached'] for e in by('parity'))
    selection={(e['t'],e['arm']):e['winner'] for e in by('selection')}
    q={r['id']:r for r in by('qfit')}
    fp={r['id']:r for r in by('original')}
    assert len(q)==32 and len(fp)==68
    active=None
    for r in rows:
        k=r['type']
        if k=='on':
            assert active is None
            active=r['id']
            if '/lora/' not in active:state(r,active)
        elif k=='off':
            assert active==r['id'] and r['state']==initial
            active=None
        elif k in ['eval','fit']:
            if r['arm']=='fp':assert r['scores']==fp[r['id']]['scores']
            if r['arm'] in arms+['lora']:
                assert active==(r['t']+'/'+r['arm']+'/'+str(r['sign']) if k=='fit' else selection[r['t'],r['arm']])
            else:assert active is None
    assert active is None
    a,b,c,d=[selection[t,'sine'] for t in tasks]
    stack=[]
    sw=by('switch')
    assert len(sw)==100
    for i,r in enumerate(sw):
        assert i==r['idx'] and i//5==r['cycle']
        goal=[[a],[b],[a,c],[d],[]][i%5]
        assert r['goal']==goal and len(r['events'])==len(stack)+len(goal)
        for e in r['events']:
            if e['undo']:assert stack.pop()==e['id']
            else:stack.append(e['id'])
            state(e,'|'.join(stack))
        assert stack==goal
        assert r['ms']>=sum(e['verifiedMs'] for e in r['events'])
    changes=[e for r in sw for e in r['events']]
    assert len(changes)==200
    summary.update(workspace=one('complete')['workspace'],native_calls=one('complete')['calls'],
        transition=times([r['ms'] for r in sw]),primitive=times([e['verifiedMs'] for e in changes]),
        kernel=times([e['kernelMs'] for e in changes]),verification=times([e['verifiedMs']-e['kernelMs'] for e in changes]),
        by_destination=[times([r['ms'] for r in sw[i::5]]) for i in range(5)],
        step_pass=all(r['ms']<20 for r in sw),fp_q_fit_changes=sum(q[i]['answer']!=fp[i]['answer'] for i in q))
    return summary

if __name__=='__main__':
    print(json.dumps(check(sys.argv[1],len(sys.argv)==2),indent=2))
