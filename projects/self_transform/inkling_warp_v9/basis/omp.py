"""Greedy diagnostic only. No packets or deployment estimates."""
import json,torch as t,sys,os
from pathlib import Path
sys.path.insert(0,'.')
from tail import get
t.set_grad_enabled(False)
targets,anchor=t.load('basis/time.pt',weights_only=True)
assert len(targets)==4
report={}
def norm(x):return t.nn.functional.normalize(x,dim=1)
def screen(tag,matrix,cols,which):
    assert matrix.shape[1]==(2304 if which else 3072)
    matrix=norm(matrix)
    truth=t.stack([targets[k][which] for k in cols])
    residual=truth.clone()
    selection=t.empty((len(cols),0),dtype=t.long)
    values={}
    for i in range(24):
        scores=(residual.float()@matrix.T).abs()
        scores.scatter_(1,selection,-1.)
        selection=t.cat([selection,scores.argmax(dim=1,keepdim=True)],dim=1)
        chosen=matrix[selection].double().transpose(1,2)
        sol=t.linalg.lstsq(chosen,truth.unsqueeze(-1),driver='gelsy').solution
        residual=truth-(chosen@sol).squeeze(-1)
        if i in [15,23]:
            capture=1-residual.square().sum(dim=1)
            values[str(i+1)]=dict(zip(cols,capture.tolist()))
    report[tag]=dict(atoms=len(matrix),energy=values,indices=dict(zip(cols,selection.tolist())))
    print(tag,values['24'],file=sys.stderr,flush=True)
screen('output/head',get('lm_head.weight').float(),list(targets),1)
screen('output/anchor',anchor,list(targets),1)
emb=get('model.embed_tokens.weight')[:200058].float()
for site in [23,17]:
    cols=[k for k in targets if k.endswith(str(site))]
    for label,proj in [('v','v_proj.linear'),('q','q_proj.linear'),('gate','o_proj.gate_proj')]:
        w=get(f'model.layers.{site}.self_attn.{proj}.weight').float()
        for basis,X in [('anchor',anchor),('E',emb)]:
            bank=X@w.T
            if label=='v':bank=bank.view(-1,8,128).repeat_interleave(3,1).flatten(1)
            screen(f'{site}/{label}/{basis}',bank,cols,0)
            del bank
print(json.dumps(report,indent=2,allow_nan=False))
