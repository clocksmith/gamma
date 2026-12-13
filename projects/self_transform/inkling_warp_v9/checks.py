"""Reconcile recorded decisions, packet IDs, energy, and transition roots."""
import json,hashlib,math,base64
from pathlib import Path
def load(f):return json.loads(Path(f+'.json').read_text())
log=list(map(json.loads,open('../inkling_warp_v8/d1.jsonl')))
def sha(b):return hashlib.sha256(b).digest()
a=load('audit')
assert a['adapter_sha']==next(v['checksum'] for v in log if v['type']=='on' and v['id']=='missing/lora/1')
assert all('.layers.23.self_attn.o_proj.lora_' in k for k in a['metadata']) and len(a['metadata'])==2
assert a['native']=={r['arm']:r['scores'][0]-r['scores'][1] for r in log if r['type']=='eval' and r['id']==a['item']}
c=a['cpu']
for r in load('parity'):
    assert abs(c['q' if r['id']==a['item'] else 'retrieve']-r['margin'])<.001
assert c['linear_activation']>0>c['selected_equal_norm'] and c['remainder']>0
assert abs(c['merged']-c['linear_activation'])<1e-5
assert abs(c['selected_equal_norm']-c['translation'])<.002
initial=next(r['initial'] for r in log if r['type']=='quantized')
for tag,n in [('programs',8),('two',2)]:
    data=load(tag)
    assert data['initial']==initial and len(data['out'])==n
    for item in data['out']:
        b=base64.b64decode(item['packet'])
        assert len(b)==500 and sha(b[:488])[:12]==b[488:] and b[:4]==(b'CL01' if n==8 else b'CL02')
        assert abs(item['relative']-.08)<=.002 and item['restored']==initial!=item['installed']
summary=load('screen')
assert not summary['eligible_for_confirmation'] and summary['recoverable']==[]
for k,r in load('calibration').items():
    if k in summary['scores']:
        assert summary['scores'][k]['correct']==r['raw']['correct']
        assert summary['scores'][k]['pairs']==r['raw']['both']
for mode,n in [('hardware',100),('software',10)]:
    trial=load('switch/'+mode)
    assert trial['flat']==initial and trial['roots']==load('switch/software')['roots']
    assert trial['leaves']==math.ceil((2304*3072*2+2304*4)/2560)
    assert trial['software']==(n==10)
    state=''
    for r in trial['results']:
        for op in r['edit']:
            if op.isupper():state+=op
            else:
                assert state.endswith(op.upper())
                state=state[:-1]
        assert state==r['target'] and r['digest']==trial['roots'][state]
    assert not state
    t=sorted(v['ms'] for v in trial['results'])
    assert len(t)==n and min(t)>0
    assert trial['summary']==dict(n=n,under20=sum(i<20 for i in t),median=(t[n//2-1]+t[n//2])/2,p99=t[math.ceil(.99*n)-1],max=t[-1])
    assert trial['pass']==(n==100 and max(t)<20)
print('Archived item, derivative-free calibration, inverse and root records checked')
