from pathlib import Path
from fractions import Fraction as F
from score_joint import G,read,lines,judge,need

def partition(pairs,base,after):
    ds=[]
    gaps=[]
    margins=[F(after[i]) for pair in pairs for i in pair]
    for p,n in pairs:
        u,v=F(after[p]),F(after[n])
        du,dv=u-F(base[p]),v-F(base[n])
        c,h=(u+v)/2,(u-v)/2
        need((-h<c<=h)==(v<=0<u),'threshold convention')
        ds.append(((du+dv)**2/4,(du-dv)**2/4,(du**2+dv**2)/2))
        gaps.append((u,v))
    a,b,t=map(sum,zip(*ds))
    need(a+b==t,'decomposition')
    return dict(yes=sum(x>0 for x in margins),flips=sum((after[i]>0)!=(base[i]>0) for i in after if i in base),
                common=float(a/t) if t else None,ordered=sum(p>n for p,n in gaps),
                ceiling=max(sum(n<=thr<p for p,n in gaps) for thr in margins),
                at_zero=sum(n<=0<p for p,n in gaps))

def turnover():
    pairs=judge.index_manifest(read('../duel/manifest.json'))[G,'val']
    targets={i for pair in pairs for i in pair}
    def observe(arm):
        rows=lines('records/eval.jsonl')
        x={r['id']:r['margin'] for r in rows if r['id'] in targets and r['arm']==arm}
        need(x.keys()==targets,'cases')
        return x
    controls=read('records/verdict.json')
    print('## Which changes could a threshold recover?\n')
    print('Descriptive analysis of the 16 validation contrasts. A flip is any decision change from base. Common movement gives the percentage of squared margin displacement shared by the two subjects in a pair. The rest changes their relative gap. Ceiling allows a single common cutoff chosen with all the answers known. [Definition](REPLAY.md).\n')
    print('| Arm | YES /32 | Flips /32 | Common movement | Ordered /16 | Complete at zero | Ceiling |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for arm in ('base','joint','drop_query','drop_output','recurrent_only'):
        s=partition(pairs,observe('base'),observe(arm))
        v=controls['validation'][arm]
        need(s['ordered']==v['ordered'] and s['at_zero']==v['complete_pairs']<=s['ceiling']<=s['ordered'],'count')
        a=s['common']
        desc='–' if a is None else f'{100*a:.3f}%'
        print(f"| {arm} | {s['yes']} | {s['flips']} | {desc} | {s['ordered']} | {s['at_zero']} | {s['ceiling']} |")

if __name__=='__main__':turnover()
