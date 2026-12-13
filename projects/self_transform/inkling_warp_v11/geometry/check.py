"""Independent finite verification. Standard library and integers only."""
import json
from pathlib import Path
def verify(rows,proof):
    if set(proof)!={'S1','S2','S3','S4'}:raise ValueError
    report={}
    for task in sorted(proof):
        table={}
        for item in rows:
            if (item['task'],item['split'])!=(task,'val'):continue
            raw=item['cell']
            if task=='S3':
                x={'0':(0,0,0),'1':(1,0,0),'2':(1,1,0),'3':(1,1,1)}[raw]
            else:
                x=tuple(int(v) for v in raw)
                if task=='S4':x=x+(0,)*(4-len(x))
            table[item['pair'],item['gold']]=x
        if len(table)!=32:raise ValueError
        report[task]={}
        for metric in ['ordered','complete']:
            p=proof[task][metric]
            w=p['weights']
            if not all(type(v) is int for v in w):raise ValueError
            def score(i,label):
                xs=table[i,label]+((1,) if metric=='complete' else ())
                return sum(a*b for a,b in zip(xs,w,strict=True))
            if metric=='ordered':
                achieved=sum(score(i,'YES')>score(i,'NO') for i in range(16))
            else:
                achieved=sum(score(i,'YES')>0>=score(i,'NO') for i in range(16))
            if type(p['count']) is not int or p['count']!=achieved:raise ValueError('construction')
            bad=[]
            for cut in p['cuts']:
                vector=[0]*len(w)
                mask=0
                for i,side,k in cut:
                    if type(i) is not int or not 0<=i<16 or type(k) is not int or k<=0:raise ValueError
                    mask|=1<<i
                    if metric=='ordered':
                        if side!='gap':raise ValueError
                        terms=(('YES',1),('NO',-1))
                    else:
                        terms=[{'pos':('YES',1),'neg':('NO',-1)}[side]]
                    for label,sign in terms:
                        a=table[i,label]+((1,) if metric=='complete' else ())
                        vector=[s+sign*k*v for s,v in zip(vector,a,strict=True)]
                if not mask or any(vector):raise ValueError('contradiction')
                bad.append(mask)
            for subset in range(1<<16):
                if subset.bit_count()>achieved and all(subset&mask!=mask for mask in bad):
                    raise ValueError('uncovered')
            report[task][metric]={'max':achieved,'w':w,'cuts':len(bad)}
    return report

if __name__=='__main__':
    print(json.dumps(verify(json.loads(Path('data.json').read_text()),json.loads(Path('geometry/proofs.json').read_text())),indent=2))
