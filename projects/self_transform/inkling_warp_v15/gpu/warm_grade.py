"""Join exact public-development token inputs to a private GPU recording. No answer keys."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from mask import attach, check, rows, runtime
from live import write, read, LIMIT


def digest(x):
    return sha256(json.dumps(x,separators=(',',':')).encode()).hexdigest()


def decode(folder, tok, stop):
    src=folder/'inputs.json'
    check(sha256(src.read_bytes()).hexdigest()=='f673522ca938ce1e6283c6f20d96d7f56fe0009f25e97adf10e8104178ba5666','inputs')
    data=read(src)
    check(data['stop']==stop==200010,'stop')
    events=list(map(json.loads,(folder/'events.jsonl').read_text().splitlines()))
    check(events[-1]['event']=='complete' and (folder/'status').read_text().strip()=='0','unfinished')
    load,=[e for e in events if e['event']=='load']
    for arm in ('timed','fresh','shots'):
        inputs=rows(tok,'dev',arm=='shots')
        check(inputs==data['examples' if arm=='shots' else 'cases'],'prompt')
        run=read(folder/(arm+'.generated'))
        trace=[r for r in events if r.get('arm')==arm and r['event']=='serve']
        close,=[r for r in events if r.get('arm')==arm and r['event']=='closed']
        prefix,=[r for r in events if r.get('arm')==arm and r['event']=='prefix']
        check(prefix['source']==digest(inputs[0]['ids'][:prefix['p']]),'common input')
        check(len(run)==len(inputs)==16 and len(trace)==32 and digest(run)==close['trace'],'incomplete')
        values={}
        for i,(row,item) in enumerate(zip(run,inputs,strict=True)):
            name=item['case']
            q=row['ids']
            check(row['case']==name and name not in values and row['end']==load['end'],'identity')
            for j in range(2):
                event,=[r for r in trace if r['index']==i and r['round']==j]
                check(event['case']==name and event['count']==len(q) and event['logits']==row['logits'],'trace')
                check(event['prompt']==digest(item['ids']) and event['choices']==digest(q),'token mismatch')
            check(1<=len(q)<=LIMIT and stop not in q[:-1],'stop')
            check(all(type(y) is int and 0<=y<tok.get_vocab_size() for y in q),'token')
            ended=q[-1]==stop
            check(ended or len(q)==LIMIT or q[-1] in row['end'],'unexpected end')
            values[name]=dict(ended=ended,tokens=len(q),text=tok.decode(q[:-1] if ended else q,skip_special_tokens=False))
        target=folder/(arm+'.predictions')
        write(target,values)
        print('decoded',arm,sha256(target.read_bytes()).hexdigest())


if __name__=='__main__':
    runtime('st15_warm_readout','dev-prompts.json,train-prompts.json,train-answers.json,retain.json')
    tok=attach()
    from corpus import STOP
    decode(Path(sys.argv[1]).resolve(),tok,STOP)
