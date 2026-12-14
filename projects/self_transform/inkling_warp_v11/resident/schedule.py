"""Single-instruction resident transitions and a fixed order of development queries."""
from pathlib import Path
import itertools,json,random
GROUPS={'A':'binding-S1','B':'binding-S2','C':'binding-S4'}
STATES=('A','AB','ABC','BC','C','AC','ABC','AB','A','')
SUBJECTS=('A','B','keep','C','C','A','B','B','A','keep')
MODES=('float','packed','merged')
SITES=(17,23)
def schedule():
    rng=random.Random(6990922)
    orders=list(itertools.permutations(MODES))+[MODES,MODES[1:]+MODES[:1],MODES[2:]+MODES[:2],MODES[::-1]]
    rng.shuffle(orders)
    assert all(max(col.count(i) for i in MODES)-min(col.count(i) for i in MODES)<=1 for col in zip(*orders))
    ids={}
    for key in GROUPS:
        pairs=rng.sample(range(16),16)
        ids[key]=[i for p in pairs for i in rng.sample([2*p,2*p+1],2)]
    keep=rng.sample(range(16),10)
    out=[]
    for b,order in enumerate(orders):
        seq=[]
        state=''
        for j,(dest,query) in enumerate(zip(STATES,SUBJECTS,strict=True)):
            assert len(set(dest)^set(state))==1
            assert query=='keep' or query in dest
            q=keep[b] if query=='keep' else ids[query].pop()
            seq.append(dict(index=10*b+j,origin=state,dest=dest,query=query,record=q))
            state=dest
        out.append(dict(block=b,arms=order,events=seq))
    assert sum(len(v) for v in ids.values())==16
    return out
if __name__=='__main__':print(json.dumps(schedule(),indent=2))
