"""Three label-aware bounds for each observed set of one or two margin vectors."""
from pathlib import Path
import json,sys
import score_duel as duel
SOURCES=('plain_lora','svd_lora','both')
METRICS=('correct','complete','ordered')
def le(a,b):
    return all(x<=y for x,y in zip(a,b,strict=True))
def counts(pairs,values):
    terms=list((values[p],values[n]) for p,n in pairs)
    return dict(correct=sum((p>0)+(n<=0) for p,n in terms),
                complete=sum(int(p>0>=n) for p,n in terms),
                ordered=sum(p>n for p,n in terms))
def graph(pairs,x):
    return [sum(1<<j for j,(_,n) in enumerate(pairs) if le(x[p],x[n])) for p,_ in pairs]
def bits(mask):
    while mask:
        bit=mask&-mask
        yield bit.bit_length()-1
        mask^=bit
def solve(pairs,x):
    n=len(pairs)
    if not 0<n<=16:raise ValueError('expected 1..16 pairs')
    arcs=graph(pairs,x)
    out=[0]*(1<<n)
    # acyclic[mask] gives the 1-based number of a possible sink (0 if cyclic).
    acyclic=bytearray(1<<n)
    acyclic[0]=n+1
    best={k:(n if k=='correct' else 0,0) for k in METRICS}
    for mask in range(1,1<<n):
        one=mask&-mask
        lost=out[mask]=out[mask^one]|arcs[one.bit_length()-1]
        c=mask.bit_count()+n-lost.bit_count()
        if c>best['correct'][0]:best['correct']=c,mask
        pc=(mask&~lost).bit_count()
        if pc>best['complete'][0]:best['complete']=pc,mask
        for i in bits(mask):
            if not (mask&arcs[i]):
                if acyclic[mask^(1<<i)]:
                    acyclic[mask]=i+1
                    if mask.bit_count()>best['ordered'][0]:best['ordered']=mask.bit_count(),mask
                break
    certificates={}
    for field,(value,selected) in best.items():
        scores={uid:0 for uid in x}
        while selected:
            i=(acyclic[selected]-1) if field=='ordered' else next(bits(selected))
            rank=selected.bit_count() if field=='ordered' else 1
            for uid in x:
                if le(x[pairs[i][0]],x[uid]):scores[uid]=max(scores[uid],rank)
            selected^=1<<i
        assert counts(pairs,scores)[field]==value
        certificates[field]=dict(maximum=value,scores=scores)
    return certificates
def calculate(manifest,results):
    pairs=duel.index_manifest(manifest)
    logits=duel.index_logits(results,pairs,'val')
    report={}
    for g in duel.GROUPS:
        report[g]={}
        cases=pairs[g,'val']
        for label in SOURCES:
            columns=SOURCES[:2] if label=='both' else (label,)
            matrix={uid:tuple(logits[g,a,None][uid] for a in columns) for pair in cases for uid in pair}
            ans=solve(cases,matrix)
            if len(columns)==1:
                row=duel.metrics(cases,logits[g,label,None])
                assert ans['complete']['maximum']==row['increasing_ceiling']
                assert ans['ordered']['maximum']==row['ordered']
            else:
                for metric in METRICS:
                    assert ans[metric]['maximum']>=max(v[metric]['maximum'] for v in report[g].values())
            report[g][label]=ans
    return report

if __name__=='__main__':
    print(json.dumps(calculate(duel.decode(Path(sys.argv[1]).read_text()),duel.read_lines(Path(sys.argv[2]))),indent=2))
