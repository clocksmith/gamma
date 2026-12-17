"""Trained residual on the last MLP down projections. Native activations are read-only."""
import hashlib
import math
from pathlib import Path
import struct
import sys
import numpy as np
import torch
from torch.nn import functional as F

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from chronology import digest
from verify import MODEL

H, D, W, K = 1152, 2304, 4, 8
SHAPE = 6*D+W*K*(1+H)
BYTES = SHAPE*4
HEAD = '38afa231a4b28ac07e0942c6c9b51da12ad6178cad83a9226ec7b7f720cdf593'
MIX = '545cd50c22de09c81558735c9ec6fd2051f8a5b3dc6b08b0cbf49e46785e36d1'
FORMAT = struct.Struct('<8sHHHH32s32s32s')
MODES = ('shared','activated')
RANKS = (2,8,32)


def bf16(b):
    return (np.frombuffer(b,'<u2').astype('<u4') << 16).view('<f4')


def rms(x):
    return x * torch.rsqrt(x.square().mean(dim=-1,keepdim=True)+1e-6)


def fixed(mixer,head):
    assert digest(mixer) == MIX and digest(head) == HEAD
    query = np.frombuffer(mixer[:D*4],'<f4').copy()
    kernel = bf16(mixer[D*4:]).reshape(D,4).T.copy()
    kernel[-1] += 1
    terminal = bf16(head).reshape(3,D)
    return (torch.from_numpy(query),torch.from_numpy(kernel)/math.sqrt(5.0),
            torch.from_numpy(terminal[0]),torch.from_numpy(terminal[1:]))


def read(raw):
    # Exactly one generated decision, or an array of such decisions.
    assert raw.shape[-1] == SHAPE and np.isfinite(raw).all()
    n = int(raw.size // SHAPE)
    data = raw.reshape(n,SHAPE)
    offset = D*6
    block = data[:,:offset].reshape(n,6,D)
    gate = data[:,offset:offset+W*K].reshape(n,W,K)
    assert (gate>=0).all() and (gate.sum(-1)>0).all()
    activations = data[:,offset+W*K:].reshape(n,W,K,H)
    z = np.einsum('nwk,nwkh->nwh',gate,activations)
    return torch.from_numpy(block.copy()),torch.from_numpy(z)


def mix(block,u):
    stack = rms(block)
    scores = (stack*u).sum(dim=-1)/48.0
    w = scores.softmax(-1)
    return (stack*w.unsqueeze(-1)).sum(dim=1)


def logits(x,scale,head):
    projection = (rms(x)*scale) @ head.T
    return 30.0*torch.tanh(projection/30.0)


def check_reconstruction(raw,reference,weights):
    u,_,scale,head=weights
    x,_=read(raw)
    mix1=mix(x[:,:5],u)
    y=logits(mix1,scale,head).numpy()
    delta=np.abs(y-reference)
    mis=np.count_nonzero(y.argmax(-1)!=reference.argmax(-1))
    return float(torch.max(abs(mix1-x[:,5]))),float(delta.max()),int(mis)


class Project:
    """Read the last mixer over four fixed states and one adaptive state."""
    def __init__(self,observations,device_scores,weights):
        self.q,self.kernel,self.norm,self.head=weights
        block,self.z=read(observations)
        self.last=block[:,4]
        self.avg_power=self.last.square().mean()
        assert self.avg_power>0
        self.frozen=rms(block[:,:4])
        self.scores=((self.frozen*self.q).sum(-1)/48)
        self.original=torch.as_tensor(device_scores,dtype=torch.float32).reshape(-1,2)
        self.baseline=self.finish(self.last)
        assert self.original.shape==self.baseline.shape

    def finish(self,last):
        h=rms(last)
        q=(h*self.q).sum(-1,keepdim=True)/48
        w=torch.cat([self.scores,q],dim=1).softmax(-1)
        y=(self.frozen*w[:,:4,None]).sum(1)+h*w[:,4,None]
        return logits(y,self.norm,self.head)

    def update(self,A,B):
        # (x A^T) B^T, applied at the MLP output before the four-tap convolution.
        residual=(self.z @ A.T) @ B.T
        return (residual*self.kernel).sum(1)

    def scores_for(self,delta):
        return self.original+(self.finish(self.last+delta)-self.baseline)

    def loss(self,delta,target):
        scores=self.scores_for(delta)
        changed=(scores-self.original)
        return (F.cross_entropy(scores,target)
                +0.02*(changed[:,1]-changed[:,0]).square().mean()
                +0.05*delta.square().mean()/self.avg_power)


def fit(project,target,rank,seed):
    assert tuple(target.shape)==(project.last.shape[0],) and set(target.tolist())<={0,1}
    gen=torch.Generator().manual_seed(seed)
    A=torch.nn.Parameter(torch.randn((rank,H),generator=gen)/math.sqrt(H))
    B=torch.nn.Parameter(torch.zeros(D,rank))
    scale=float(torch.sqrt(project.avg_power/project.z.square().mean()/rank))
    assert 0<scale<1e9
    optimizer=torch.optim.AdamW([A,B],lr=.01,weight_decay=.01,foreach=False)
    best=math.inf
    for step in range(65):
        optimizer.zero_grad(set_to_none=True)
        change=project.update(A,B*scale)
        loss=project.loss(change,target)
        value=float(loss.detach())
        assert math.isfinite(value)
        if step==0:
            initial=value
        if value<best:
            best=value
            saved=(A.detach().clone(),B.detach()*scale)
            best_step=step
        if step==64:break
        loss.backward()
        optimizer.step()
    result=tuple(v.to(dtype=torch.bfloat16).float() for v in saved)
    assert all(torch.isfinite(v).all() for v in result)
    def stats(tensors):
        d=project.update(*tensors)
        s=project.scores_for(d)
        return dict(loss=float(project.loss(d,target)),joint_votes=int((s.argmax(-1)==target).sum()))
    before,after=map(stats,[saved,result])
    return result,dict(start=initial,step=best_step,unrounded=before,rounded=after,fold=scale)


def serialize(profile,job,mode,rank,pairs):
    count=MODES.index(mode)+1
    assert len(pairs)==count and rank in RANKS
    encoded=FORMAT.pack(b'INKDOWN1',count,rank,D,H,bytes.fromhex(MODEL),bytes.fromhex(profile),bytes.fromhex(job))
    for a,b in pairs:
        assert a.shape==(rank//count,H) and b.shape==(D,rank//count)
        for x in (a,b):
            y=x.to(dtype=torch.bfloat16)
            assert torch.isfinite(y).all() and torch.equal(y.float(),x)
            encoded+=y.contiguous().view(torch.int16).numpy().astype('<i2',copy=False).tobytes()
    return encoded+hashlib.sha256(encoded).digest()


def open_file(raw,approval,profile,job,mode,rank):
    if len(raw)!=FORMAT.size+32+2*rank*(D+H) or digest(raw)!=approval:
        raise ValueError('Unrecognized lesson')
    if raw[-32:]!=hashlib.sha256(raw[:-32]).digest():
        raise ValueError('Lesson digest mismatch')
    count=MODES.index(mode)+1
    expected=(b'INKDOWN1',count,rank,D,H,bytes.fromhex(MODEL),bytes.fromhex(profile),bytes.fromhex(job))
    if FORMAT.unpack_from(raw)!=expected or rank not in RANKS:
        raise ValueError('Unexpected lesson owner, job, shape or model')
    data=bf16(raw[FORMAT.size:-32]).reshape(count,-1)
    if not np.isfinite(data).all():
        raise ValueError('Nonfinite lesson')
    r=rank//count
    return [(torch.from_numpy(x[:r*H].reshape(r,H)),torch.from_numpy(x[r*H:].reshape(D,r))) for x in data]
