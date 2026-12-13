"""Post hoc feasibility bounds. Never use validation thresholds for prediction."""
from pathlib import Path
import json
def bounds(pairs):
    # YES iff margin > t. A complete pair requires n <= t < y.
    trials={n for n,y in pairs}|{y for n,y in pairs}
    trials.add(float('-inf'))
    return dict(ordered=sum(n<y for n,y in pairs),
                complete=sum(n<=0<y for n,y in pairs),
                max_complete=max(sum(n<=t<y for n,y in pairs) for t in trials),
                max_correct=max(sum(int(n<=t)+int(y>t) for n,y in pairs) for t in trials),
                yes=sum(v>0 for p in pairs for v in p))
def compare(rows,path,arms):
    data=[json.loads(l) for l in Path(path).read_text().splitlines()]
    values={(x['arm'],x['id']):x['margin'] for x in data}
    out={}
    for name,items in rows.items():
        d={(x['pair'],x['gold']):x['id'] for x in items}
        assert len(d)==len(items)
        def margins(arm):
            return [(values[arm,d[i,'NO']],values[arm,d[i,'YES']]) for i in sorted({k for k,_ in d})]
        out[name]={arm:bounds(margins(arm)) for arm in arms}
        a,b=map(margins,arms[:2])
        out[name]['order_fixed']=sum(n>=y and N<Y for (n,y),(N,Y) in zip(a,b))
        out[name]['order_lost']=sum(n<y and N>=Y for (n,y),(N,Y) in zip(a,b))
    return out
if __name__=='__main__':
    data=json.loads(Path('validation.json').read_text())
    print(json.dumps(compare(data,'predictions.jsonl',['base','rank4','icl4','icl8']),indent=2))
