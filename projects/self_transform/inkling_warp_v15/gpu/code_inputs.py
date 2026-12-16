"""Tokenize ordinary development prompts. Decode only the device's free choices."""
from hashlib import sha256
from orders import orders
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from mask import attach, check, rows, runtime
from live import write, read, LIMIT


def materialize(output, f, inputs, groups):
    def digest(x):
        return sha256(json.dumps(x,separators=(',',':')).encode()).hexdigest()
    events=list(map(json.loads,(output/'events.jsonl').read_text().splitlines()))
    for arm in groups:
        run=read(output/(arm+'.generated'))
        trace=[r for r in events if r.get('arm')==arm and r.get('kind')=='code']
        close,=[r for r in events if r.get('arm')==arm and r['event']=='closed']
        check(len(run)==len(trace)==16 and digest(run)==close['trace'],'incomplete')
        values={}
        for row,item,event in zip(run,inputs[arm],trace,strict=True):
            name=item['case']
            orders(output,event)
            q=row['ids']
            check(row['case']==name==event['case'] and name not in values,'identity')
            check(event['prompt']==digest(item['ids']) and event['choices']==digest(q),'token mismatch')
            check(1<=len(q)<=LIMIT and STOP not in q[:-1],'stop')
            check(all(type(y) is int and 0<=y<tok.get_vocab_size() for y in q),'token')
            ended=q[-1]==STOP
            check(ended or len(q)==LIMIT or q[-1] in row['end'],'unexpected end')
            values[name]=dict(ended=ended,tokens=len(q),
                 text=tok.decode(q[:-1] if ended else q,skip_special_tokens=False))
        target=output/(arm+'.predictions')
        write(target,values)
        print('decoded',arm,sha256(target.read_bytes()).hexdigest(),file=f)


if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    runtime('st15_code_inputs','dev-prompts.json,train-prompts.json,train-answers.json,retain.json')
    tok=attach()
    import measure
    from corpus import STOP
    facts=measure.keep(tok)
    source=next(x for x in map(json.loads,(ROOT/'receipts/cpu01.jsonl').read_text().splitlines())
                if x.get('arm')=='neutral' and 'top' in x)
    check(source['kept']==15 and source['sha'].startswith('1d71fc86783e4a2802809948aee26ff8'),'baseline')
    success=[x==y[-1][0] for x,y in zip(source['top'],facts,strict=True)]
    check(STOP==200010 and sum(success)==15,'reference')
    cases=rows(tok,'dev')
    examples=rows(tok,'dev',True)
    check(len(cases)==len(examples)==16 and all(x['case']==y['case'] for x,y in zip(cases,examples)),'cases')
    data=dict(stop=STOP,facts=[dict(case=x[1],ids=x[2]) for x in facts],cases=cases,examples=examples)
    if sys.argv[2]=='make':
        write(root/'inputs.json',data)
        print('tokens',sha256((root/'inputs.json').read_bytes()).hexdigest())
        print('reference',source['top'],'keep',[int(t) for t in success])
        for k in ['cases','examples','facts']:
            print(k,[len(r['ids']) for r in data[k]])
    else:
        check(read(root/'inputs.json')==data,'prompt mismatch')
        arms=sys.argv[2:]
        check(arms and set(arms)<={'fresh','timed','shots','plain','value'},'arm')
        materialize(root,sys.stdout,{a:examples if a=='shots' else cases for a in arms},arms)
