"""Local FP32 differential of the two-token loss. Run after native model exit."""
import os, sys, json, hashlib, time
from pathlib import Path
import torch as t
from torch.autograd import forward_ad as ad
from tail_probe import library

t.set_grad_enabled(False)
assert t.get_num_threads()==6
def sha(b):return hashlib.sha256(b).hexdigest()
root=Path(os.environ['MODEL'])
raw=(root/'manifest.json').read_bytes()
run=Path(sys.argv[1])
log=list(map(json.loads,run.read_text().splitlines()))
assert log[0]['pin']==sha(raw) and log[-1]['type']=='done'
m=json.loads(raw)
def get(name,select=None):
    meta=m['tensors'][name]
    dtype={'BF16':t.bfloat16,'F32':t.float32,'U8':t.uint8,'F8_E4M3':t.uint8}[meta['dtype']]
    skip=0 if select is None else 4608*select
    remaining=meta['size'] if select is None else 4608
    parts=bytearray()
    for span in meta.get('spans',[meta]):
        if skip>=span['size']:
            skip-=span['size']
            continue
        n=min(remaining,span['size']-skip)
        with (root/m['shards'][span.get('shardIndex',span.get('shard'))]['filename']).open('rb') as f:
            f.seek(span['offset']+skip)
            parts.extend(f.read(n))
        remaining-=n
        skip=0
        if not remaining:break
    assert not remaining
    w=t.frombuffer(parts,dtype=dtype)
    if select is not None:return w.half().float()
    return (w.float() if dtype==t.bfloat16 else w).view(meta['shape'])

Model,rms,mix,conv=library()
model=object.__new__(Model)
pre='model.layers.23.'
w={k[len(pre):]:get(k) for k in m['tensors'] if k.startswith(pre) and k[len(pre):].startswith(('mlp.','mlp_input.','post_'))}
query=get('model.final_input.query')
gamma=get('model.norm.weight')
Y,N=log[2]['Y'],log[2]['N']
head=t.stack([get('lm_head.weight',y) for y in (Y,N)])
W=t.from_file('baseline.bin',size=2304*3072).view(2304,3072)
stamps=json.load(open('delta.json'))
cases={v['id']:v for v in json.load(open('cases.json'))}
tapes={}
for v in log:
    if v['type']!='tail':continue
    i=v['id']
    b=Path(str(run)+'.'+i+'.bin').read_bytes()
    assert sha(b)==v['checksum']
    data=t.frombuffer(bytearray(b),dtype=t.float32)
    tapes[i]=(data[:7*3072].reshape(7,3072),*data[7*3072:].reshape(v['nblocks'],7,2304).unbind())
assert len(tapes)==32

def execute(direction,amount):
    model.routes=[]
    results=[]
    for inputs,proj in zip(batch,base):
        k,h,*states=inputs
        a=conv(proj+(k[:,cols]@direction.T)*amount,w['post_attention_convolution.conv1d.weight'])+h
        a=a[3:]
        blocks=[v[3:] for v in states]
        z=mix(blocks+[a],w['mlp_input.query'])[0]
        z=rms(z)*w['post_attention_layernorm.weight']
        o=a+conv(model.moe(z,w,23),w['post_mlp_convolution.conv1d.weight'])
        feat=(rms(mix(blocks+[o],query)[0])*gamma)[-1]
        results.append(30*(head@feat/30).tanh())
    scores=t.stack(results)
    return (-scores.log_softmax(-1)[t.arange(8),gold]).mean(),t.cat(model.routes),scores

out=[]
for name,d in stamps.items():
    family,arm=name.split('-')
    ids=[i for i in tapes if cases[i]['t']==family]
    batch=[tapes[i] for i in ids]
    gold=t.tensor([int(cases[i]['gold']=='NO') for i in ids])
    base=[inp[0]@W.T for inp in batch]
    cols=d['cols']
    assert sha(Path(name+'.delta').read_bytes())==d['sha']
    delta=t.from_file(name+'.delta',size=2304*88).view(2304,88)
    stamp=time.perf_counter()
    with ad.dual_level():
        L,ids0,score=execute(delta,ad.make_dual(t.tensor(0.),t.tensor(1.)))
        val,slope=ad.unpack_dual(L)
        assert t.isfinite(slope)
    timing=time.perf_counter()-stamp
    eps=.002
    left,il,_=execute(delta,-eps)
    right,ir,_=execute(delta,eps)
    full,ig,full_score=execute(delta,1.)
    def changes(x):return int((x.sort(1).values!=ids0.sort(1).values).any(1).sum())
    def native(tag):
        events=[v for v in log if v['type']==tag and v['id'] in ids and
             (tag=='qfit' or (v['arm']==arm and v['sign']==1))]
        assert [v['id'] for v in events]==ids
        return t.tensor([v['scores'] for v in events])
    def compare(x,y):return dict(max_gap=float((x-y).abs().max()),flips=int((x.argmax(1)!=y.argmax(1)).sum()))
    out.append(dict(name=name,base=float(val),slope=float(slope),finite_difference=float((right-left)/(2*eps)),
                    positive_loss=float(full),route_changes=[changes(il),changes(ir),changes(ig)],seconds=timing,
                    base_check=compare(score,native('qfit')),positive_check=compare(full_score,native('fit'))))
print(json.dumps(out,indent=2,allow_nan=False))
