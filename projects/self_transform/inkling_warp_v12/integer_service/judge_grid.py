"""Offline complete-sequence checks. The serving host never receives these keys."""
from pathlib import Path
from collections import defaultdict
import sys,hashlib
import judge16 as grade
from judge16 import read,pin,need,pack,verified,score,Tokenizer


def inputs(folder,layout):
    out=read(folder/'outputs.json')
    end=read(folder/'closing.json')
    jobs=[j for j in layout['jobs'] if j['prompt']=='base']
    need(end['outputs']==pin(out) and end['inputs']==pin(jobs) and
         end['stamp']['full']==read(folder/'opening.json')['scope']['full'],'commitment')
    seen=defaultdict(list)
    for job,event in zip(jobs,read(folder/'work.json'),strict=True):
        need(event['job']==job,'request')
        key=job['task']+'-'+job['arm']
        r=layout['schedule'][job['task']]['base'][job['group']]
        v=event['work']
        need(v['inputs']==r['stored'] and v['keys']==r['keys'],'labels')
        seen[key].append((r['keys'],v['output_ids']))
    need(set(out)==set(seen) and len(out)==20 and sum(x['count'] for x in out.values())==1160,'coverage')
    items={}
    for key,meta in out.items():
        path=folder/(key+'.private')
        x=read(path)
        need(path.read_bytes()==pack(x),'canonical')
        verified(x,key,seen[key],meta,96 if key[0]=='H' else 48)
        items[key]=x
    return items


def assess(folder,call_index,call_gold,language,tokfile,destination):
    items=inputs(folder,read(grade.HERE/'requests.json'))
    call=read(call_gold)
    need(pin(call)==read(call_index)['metadata'],'call key')
    answers={'M':{r['case']:r for r in call['dev']}}
    for tag,name in [('T','tags'),('P','phones')]:
        gold=read(language/(name+'-judge.json'))
        index=read(grade.HERE/'../speech_tasks'/(name+'-index.json'))
        need(pin(gold)==index['audit'] and hashlib.sha256(tokfile.read_bytes()).hexdigest()==index['tokenizer'],'task key')
        answers[tag]={k['case']:k['target'] for k in gold['dev']}
    tok=Tokenizer.from_file(str(tokfile))
    result={}
    for key,raw in items.items():
        tag=key[0]
        if tag!='H':need(set(raw)==set(answers[tag]),'roster')
        result[key]={i:score(tag,i,y,tok,answers) for i,y in raw.items()}
    with destination.open('xb') as dst:dst.write(pack(result)+b'\n')


if __name__=='__main__':
    need(len(sys.argv)==7,'arguments')
    assess(*map(Path,sys.argv[1:]))
