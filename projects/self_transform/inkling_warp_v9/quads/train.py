"""Terminal attention positive control. No holdout access. CPU only."""
from pathlib import Path
import sys,torch as t,json,time,hashlib
sys.path.insert(0,'basis')
sys.path.insert(0,'.')
from tail import W,head,w,query,gamma,tapes,get
from engine import Model,rms,mix,checks
m=object.__new__(Model)
t.set_grad_enabled(True)
fp=get('model.layers.23.self_attn.o_proj.linear.weight').half().float()
def batch(prefix):
    data=tapes(f'quads/{prefix}.log')
    keys=sorted(data)
    assert len(keys)==64
    return keys,t.stack([data[k][0] for k in keys]),t.stack([data[k][1] for k in keys]),t.stack([t.stack(data[k][2:]) for k in keys])
def last4(x,conv):
    return (x[:,3:]+sum(x[:,3-k:7-k]*conv[:,0,3-k] for k in range(4)))/5**.5
def score(batch,base,a=None,b=None):
    ids,k,h,states=batch
    p=k@base.T
    if a is not None:p=p+(k@a).unsqueeze(-1)*b
    z=last4(p,w['post_attention_convolution.conv1d.weight'])+h[:,3:]
    blocks=[d[:,3:].reshape(-1,2304) for d in states.unbind(1)]
    z=z.reshape(-1,2304)
    f=rms(mix(blocks+[z],w['mlp_input.query'])[0])*w['post_attention_layernorm.weight']
    experts=m.moe(f,w,23).view(-1,4,2304)
    y=z.view(-1,4,2304)[:,-1]+(experts[:,-1]+(experts*w['post_mlp_convolution.conv1d.weight'][:,0,:].T).sum(1))/5**.5
    feat=rms(mix([d.view(-1,4,2304)[:,-1] for d in blocks]+[y],query)[0])*gamma
    return -(30*(feat@head.T/30).tanh()).diff().squeeze(-1)

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
path='quads/adapter.f32'
if sys.argv[1]=='train':
    train=batch('train')
    labels={r['id']:r['gold'] for r in json.load(open('quads/train-key.json'))}
    y=t.tensor([1. if labels[k]=='YES' else -1. for k in train[0]])
    keys=train[1][:,-1]
    a=t.nn.functional.normalize((y[:,None]*keys).mean(0),dim=0).requires_grad_()
    b=t.zeros(2304,requires_grad=True)
    optimizer=t.optim.Adam([a,b],lr=.005,foreach=False)
    def objective(v):return t.nn.functional.softplus(-y*score(train,W,a,v)).mean()
    history=[]
    for i in range(12):
        optimizer.zero_grad()
        loss=objective(b)
        loss.backward()
        assert t.isfinite(loss) and t.isfinite(a.grad).all() and t.isfinite(b.grad).all()
        if i==0:
            direction=b.grad/b.grad.norm()
            with t.no_grad():
                eps=1e-4
                fd=float((objective(b+direction*eps)-objective(b-direction*eps))/(2*eps))
                check=dict(slope=float(direction@b.grad),finite_difference=fd,eps=eps)
                assert abs(fd/check['slope']-1)<.03,check
        history.append(float(loss.detach()))
        optimizer.step()
        with t.no_grad():a.div_(a.norm())
        print(i,history[-1],file=sys.stderr,flush=True)
    t.cat([a.detach(),b.detach()]).numpy().tofile(path)
    print(json.dumps(dict(bytes=Path(path).stat().st_size,sha=digest(path),history=history,adjoints=checks,check=check),indent=2))
elif sys.argv[1]=='validate':
    assert digest(path)==json.load(open('quads/fit.json'))['sha']
    a,b=t.from_file(path,size=3072+2304).split([3072,2304])
    val=batch('validation')
    out=[]
    with t.no_grad():
        for arm,values in [('fp',score(val,fp)),('q',score(val,W)),('rank1',score(val,W,a,b))]:
            for k,v in zip(val[0],values):out.append(dict(id=k,arm=arm,margin=float(v)))
    print(json.dumps(out,indent=2,allow_nan=False))
else: raise ValueError
