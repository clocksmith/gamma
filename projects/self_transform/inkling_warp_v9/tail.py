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
run=Path("d1.jsonl")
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
if __name__=='__main__': (head[0]-head[1]).numpy().tofile('dir.bin')

W=t.from_file('baseline.bin',size=2304*3072).reshape(2304,3072)
def read_tape(path,checksum):
    b=Path(path).read_bytes()
    assert sha(b)==checksum
    x=t.frombuffer(bytearray(b),dtype=t.float32)
    return (x[:7*3072].reshape(7,3072),*x[7*3072:].reshape(5,7,2304).unbind())

def tapes(name,folder="cache"):
    data={}
    for line in Path(name).read_text().splitlines():
        if not line.startswith('{'): continue
        v=json.loads(line)
        data[v['id']]=read_tape(Path(folder)/v['file'],v['sha'])
    return data

def forward(x,proj):
    model.routes=[]
    _,h,*states=x
    a=(conv(proj,w['post_attention_convolution.conv1d.weight'])+h)[3:]
    blocks=[v[3:] for v in states]
    z=mix(blocks+[a],w['mlp_input.query'])[0]
    z=rms(z)*w['post_attention_layernorm.weight']
    o=a+conv(model.moe(z,w,23),w['post_mlp_convolution.conv1d.weight'])
    feat=(rms(mix(blocks+[o],query)[0])*gamma)[-1]
    scores=30*(head@feat/30).tanh()
    return float(scores[0]-scores[1]),dict(projection=proj,residual=a,feature=feat)

def read_adapter(path):
    data=Path(path).read_bytes()
    n=int.from_bytes(data[:8],'little')
    meta=json.loads(data[8:8+n])
    assert list(meta)==['base_model.model.model.layers.23.self_attn.o_proj.lora_'+s+'.weight' for s in 'AB']
    x=t.frombuffer(bytearray(data[8+n:]),dtype=t.float32)
    assert len(x)==2304+3072
    return x[:3072],x[3072:],meta,sha(data)
