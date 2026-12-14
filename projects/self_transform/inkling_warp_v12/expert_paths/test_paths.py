"""Compare the selected 8 against an independent lexicographic reference."""
import random
import torch as t
from paths_forward import Gate,STEPS,observer,model,need,choose

def demo():
    rng=random.Random(389651)
    gate=Gate(6)
    for j,i in enumerate(STEPS):
        scores=t.tensor([[rng.randrange(9)/16 for u in range(128)] for m in range(gate.n)])
        bias=t.tensor([rng.randrange(5)/32 for u in range(128)])
        ranked=scores+bias
        ref=t.tensor([sorted(range(128),key=lambda k:(-row[k],k))[:8] for row in ranked.tolist()])
        kept=gate(scores,ref,{'mlp.gate.e_score_correction_bias':bias},i)
        need(t.equal(ref,kept),'observed')
        ids=t.tensor([rng.sample(range(128),8) for _ in range(gate.n)])
        compare=t.tensor([sorted(unit,key=lambda k:(-row[k],k)) for unit,row in zip(ids.tolist(),ranked.tolist(),strict=True)])
        need(t.equal(choose(ranked,ref,ids,'set'),compare) and t.equal(choose(ranked,ref,ids,'order'),ids),'reference')
        need(t.equal(choose(ranked,ref,ref,'set'),ref),'same')
    routes,margins,proposed=gate.close()
    need(t.equal(routes,proposed) and int((margins==0).sum())>0,'ties')
    task=observer(model)
    need('observe' in task.__code__.co_names,'visitor')
    print('verified native, ties, exact orders and fixed sets',len(routes)*gate.n)
if __name__=='__main__':demo()
