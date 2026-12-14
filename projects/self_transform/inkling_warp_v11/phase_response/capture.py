"""Read the actual post-gate inputs at the final prompt position on each active pass."""
import time,sys,json,hashlib
from pathlib import Path
import torch as t
import peft_grid as grid
from public_data import roster,union,sites,eligible,read_public,digest,require
from peft_session import Attention,install,evaluate,say,record
from turn_session import prompt

SITES=(5,11,12,15,17,21,23)
TAPS=tuple(k for k in (*range(6),*list(range(6,18))*3,*range(18,24)) if k in SITES)
NAME="self_attn.o_proj.linear.weight"

class Capture(Attention):
    def start(self,tree):
        self.ends=tree.ends
        self.inputs=[]
        self.calls=[]
    def read(self,x,i,name):
        if name==NAME and i in SITES:
            self.calls.append(i)
            a=x[self.ends].detach().contiguous()
            require(a.shape==(16,3072) and a.dtype==t.float32 and t.isfinite(a).all(),'key shape')
            self.inputs.append(a)
        return super().read(x,i,name)
    def save(self,path):
        require(tuple(self.calls)==TAPS,'tap order')
        stack=t.stack(self.inputs)
        data=grid.bytes_of(stack)
        with path.open('xb') as f:f.write(data)
        self.inputs=[]
        return dict(calls=self.calls,sha=digest(data),size=len(data),shape=list(stack.shape))

def main():
    require(sys.argv[1:]==['--public-factors'],'requires public factors')
    from run import model,root,tokenizer,initialize,Paths
    from batches import PIN,message
    require(digest((root/'tokenizer.json').read_bytes())==PIN and sys.byteorder=='little','identity')
    manifest=json.loads((root/'manifest.json').read_text())['tensors']
    inventory=roster()
    prior=json.loads(Path('identity.json').read_text())
    questions=json.loads(Path('retain.json').read_text())
    tasks=json.loads(Path('turns.json').read_text())
    panels=dict(common=Paths([tokenizer.encode(message('Answer the factual question.',r['text'])).ids for r in questions]),
                shift=Paths([tokenizer.encode(prompt(tasks['policy'],r[1])).ids for r in tasks['items']]))
    begin=time.perf_counter()
    m=initialize()
    st=grid.Lattice(m,union(inventory))
    m.attention=Capture(st)
    m.__class__=install(model)
    require(st.initial['root']==prior['base'],'initial digest')
    for j in range(10):
        if j==0:
            factors={}
            gain=1.
            meta=None
        else:
            pin,row=inventory[j-1]
            require(eligible(row) and all((i,NAME) in sites(row) for i in SITES),'site unavailable')
            factors,meta=read_public(pin,row,manifest)
            gain=row['alpha']/row['rank']
        rec=dict(index=j,files=meta,panels={})
        for part,tree in panels.items():
            m.attention.start(tree)
            z,observed=evaluate(m,tree,overlay=factors,gain=gain)
            if part=='common' or j in (0,6):
                require(observed['sha']==prior[part][str(j)],'prior logit digest')
            result=m.attention.save(Path('cache')/f'{j:02d}.{part}.f32')
            rec['panels'][part]=dict(tap=result,logits=observed['sha'],model_s=observed['model_s'],
                                    rss_kib=observed['rss_kib'],uses=observed['uses'],overlaid=observed['overlaid'])
            say(j,part)
            del z
        del factors
        record(f'checks/{j:02d}.json',rec)
    final,seconds=st.snapshot()
    require(final==st.initial,'weights changed')
    record('checks/complete.json',dict(final=final['root'],hash_s=seconds,elapsed_s=time.perf_counter()-begin))

if __name__=='__main__':main()
