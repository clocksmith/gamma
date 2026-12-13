"""Executable causal and adjoint checks on synthetic tensors, independent of model files."""
from pathlib import Path
import ast,torch as t
src=ast.parse(Path('run.py').read_text())
node=next(n for n in src.body if isinstance(n,ast.ClassDef) and n.name=='Paths')
scope={'t':t}
exec(compile(ast.Module(body=[node],type_ignores=[]),'trie','exec'),scope)
Paths=scope['Paths']
t.manual_seed(85910)
seqs=[[1,2,3,4,5,6],[1,2,3,4,9,1,2],[1,2,7,4,5],[1,8,9],[1,2,3],[6,1,2,3,4]]
tree=Paths(seqs)
paths=[]
for i,end in enumerate(tree.ends):
    dist=tree.dist[end]
    indices=(dist>=0).nonzero().flatten()
    assert [tree.ids[j] for j in indices]==seqs[i]
    assert dist[indices].tolist()==list(range(len(seqs[i])-1,-1,-1))
    paths.append(indices)
n=len(tree.ids)
def rand(*args):
    return t.randn(*args,dtype=t.float64,requires_grad=True)
def check(dynamic):
    x=rand(n,256)
    c=rand(4,256) if dynamic else rand(256,1,4)
    w=rand(n,2,4) if dynamic else None
    params=(x,c,w) if dynamic else (x,c)
    y=tree.conv(x,c,w)
    losses=[]
    for ind in paths:
        v=x[ind]
        z=v.clone()
        for j in range(min(len(v),4)):
            coef=c[j]+w[ind[j:],:,j].repeat_interleave(128,1) if dynamic else c[:,0,3-j]
            z[j:]+=v[:len(v)-j]*coef
        z=z/(3 if dynamic else 5**.5)
        t.testing.assert_close(z,y[ind])
        losses.append(z.square().sum())
    g=t.autograd.grad(sum(losses),params)
    gt=t.autograd.grad(sum(y[ix].square().sum() for ix in paths),params)
    for a,b in zip(g,gt):t.testing.assert_close(a,b)
check(True);check(False)
q,k,v=[rand(n,16) for _ in range(3)]
att=(q@k.T).masked_fill(tree.dist<0,-t.inf).softmax(1)@v
for ix in paths:
    mask=t.ones(len(ix),len(ix),dtype=t.bool).triu(1)
    solo=(q[ix]@k[ix].T).masked_fill(mask,-t.inf).softmax(1)@v[ix]
    t.testing.assert_close(solo,att[ix])
print('Causal prefix paths, attention, convolutions and their convolution adjoints passed.')
