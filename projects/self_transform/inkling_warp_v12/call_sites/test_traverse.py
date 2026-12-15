"""Small, independent adjoint checks. No requests, model weights or adapter fitting."""
from types import SimpleNamespace
import hashlib, gzip, io, csv, tempfile, json
from pathlib import Path
import torch as t
import probe
import observations as obs
from traverse import Traverse
from test_probe import mock

def l2(x,limit=128**.5*2):
    return x*(limit/(x.norm(dim=-1,keepdim=True)+1.e-6)).clamp(max=1)

class Toy:
    def __init__(self,api):
        self.api=api
        self.layers={i:{f:.12*t.randn(12,12) for f,_,_ in obs.SITES.values()} for i in range(24)}
        self.attention=probe.bp.SiteCalls(self)
        self.d={"lm_head.weight":t.randn(23,12)}
        self.inputs=t.randn(6,12)
        self.q=t.zeros(6,24,128)
        self.q[1,:,0]=30
        self.q[3,0,0]=23
        self.q[4,:,0]=22
        self.k=t.zeros_like(self.q)
        self.k[0,0:3,0]=30
        self.k[5,:,0]=25

    def hidden(self,ids):
        h=self.inputs
        for i in obs.VISITS:
            self.api.l2(self.q)
            self.api.l2(self.k)
            self.api.l2(self.q[:,:,:16],8)
            for j,(key,_,_) in enumerate(obs.SITES.values()):
                a=self.attention.read(h,i,key)
                h=(h+.06*a).tanh()
        return h

    def logits(self,h):return h@self.d["lm_head.weight"].T


def check():
    t.manual_seed(317)
    t.set_grad_enabled(False)
    api=SimpleNamespace(l2=l2)
    # Two prompts share both starting tokens. First prompt ends on the common node.
    tree=SimpleNamespace(ids=[1,2,3,4,5,6],ends=[1,2,4,5],conv=None,dist=t.tensor([
        [0,-1,-1,-1,-1,-1], [1,0,-1,-1,-1,-1], [2,1,0,-1,-1,-1],
        [2,1,-1,0,-1,-1],[3,2,-1,1,0,-1],[4,3,-1,2,1,0]]))
    rows=[{"ids":[1,2],"goal":[3,9]},{"ids":[1,2,4,5],"goal":[6,9]}]
    pop=obs.populations(tree,rows)
    assert pop.tolist()==[[1,1,1,1,1,1],[2,2,0,1,1,0],[0,1,1,0,1,1]]
    m=Toy(api)
    params={(i,name):m.layers[i][k] for i in range(24) for name,(k,_,_) in obs.SITES.items()}
    y=t.tensor([3,9,6,9])
    tags=["action","stop","value","stop"]
    probe.cost.pass_vjp=mock
    for overlay in ([],[{i:(t.randn(1,12),t.randn(12,1)) for i in probe.rf.SITES}]):
        old=probe.pass_one(m,tree,y,tags,overlay,True)
        z=Traverse(api,params,[rows,rows])
        for j in range(2):
            new=z.batch(m,tree,y,tags,overlay,j==0)
            assert api.l2 is l2 and old[2:5]==new[2:5]
            for p in (0,1):
                for i in probe.rf.SITES:
                    assert t.equal(old[p][i],new[p][i])
        assert z.count==8 and all(x.grad is None and not x.requires_grad for x in params.values())
        with t.enable_grad():
            # Independent reference with an explicit overlay and full CE gradient.
            v={k:x.clone().requires_grad_() for k,x in params.items()}
            h=m.inputs
            for i in [*range(6),*list(range(6,18))*3,*range(18,24)]:
                for name in obs.SITES:
                    mat=v[i,name]
                    if overlay and name=="o_proj" and i in probe.rf.SITES:
                        a,b=overlay[0][i]
                        mat=mat+b@a
                    h=t.tanh(h+.06*(h@mat.T))
            ce=t.nn.functional.cross_entropy(m.logits(h[tree.ends]),y)
            ref=t.autograd.grad(ce,tuple(v.values()))
            for k,g in zip(v,ref,strict=True):
                assert t.allclose(z.acc[k]*(probe.TOTAL/8),g,rtol=4.e-5,atol=1.e-7)
        report=z.caps.report()
        assert len(report)==96
        for x in report:
            if x["kind"]=="q":
                assert x["prompt"]["hits"]==[6]+[4]*23
                assert x["predictions"]["hits"]==[2]*24
                assert x["nodes"]["hits"]==[4]+[2]*23
            else:
                assert x["nodes"]["hits"]==[4]+[2]*7
                assert x["predictions"]["hits"]==[2]*8
                assert x["prompt"]["hits"]==[4]+[0]*7
        assert all(sum(r["predictions"]["hits"])>0 for r in report)
    bad=m.k.clone()
    bad[0,1,0]=0
    for call in (lambda:api.l2(m.q),lambda:(api.l2(m.q),api.l2(bad))):
        try:obs.Caps().measured(api,pop,call)
        except ValueError:assert api.l2 is l2
        else:raise AssertionError("bad clipping call accepted")
    with tempfile.TemporaryDirectory() as path:
        path=Path(path)/"toy.csv.gz"
        dst=obs.SpectrumFile(path)
        for i,mat in enumerate((t.randn(11,17),t.zeros(12,3),t.eye(4))):
            stats,values=obs.singular(mat)
            assert stats["components"]==min(mat.shape)
            dst.write("base",i,"q_proj",values)
        assert dst.close()==hashlib.sha256(path.read_bytes()).hexdigest()
        data=list(csv.DictReader(io.StringIO(gzip.decompress(path.read_bytes()).decode())))
        assert len(data)==18 and all(float(x["singular_value"])==1 for x in data[-4:])
    return dict(states=2,leaves=120,passes=48,q_heads=24,k_heads=8,spectra=3,rejected=2)

if __name__=="__main__":print(json.dumps(check(),sort_keys=True))
