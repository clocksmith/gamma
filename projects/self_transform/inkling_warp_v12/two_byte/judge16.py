"""Independent grading in the private replay directory after freezing emission digests.

No calls to a model. Interpret only the restricted arithmetic grammar. Never
execute generated source. Keep all prompts, sequences and strings private.
"""
from pathlib import Path
import sys,json,hashlib
from judge_jobs import read,need,pack,pin,metric
import slot_score,grade_functions
from tokenizers import Tokenizer

HERE=Path(__file__).resolve().parent
END=200010


def verified(ids,arm,batches,record,limit):
    need(pin(ids)==record['sha'] and len(ids)==record['count'] and
         sum(map(len,ids.values()))==record['tokens'],'output set')
    for k,b in batches:
        need(pin({item:ids[item] for item in k})==b,'event output')
    need(sorted(k for block,_ in batches for k in block)==sorted(ids),'coverage '+arm)
    for v in ids.values():
        need(type(v) is list and 0<len(v)<=limit and END not in v[:-1] and
             all(type(x) is int and 0<=x<200058 for x in v) and
             (v[-1]==END or len(v)==limit),'stop')


def score(task,k,token_ids,tok,ref):
    stop=token_ids[-1]==END
    txt=tok.decode(token_ids[:-1] if stop else token_ids,skip_special_tokens=False)
    record=dict(n=len(token_ids),sha=pin(token_ids),ended=stop)
    if task=='H':
        z=grade_functions.score(k,txt,stop)
        result=dict(correct=z['success'],parsed=z['raw']['parse'],hits=z['raw']['hits'],
                    translated=z['semantic'],recovered=z['converted']['hits'])
    elif task=='M':
        z=slot_score.prediction(txt,stop,ref[task][k])
        result=dict(correct=z['exact'],**z)
    else:
        z=metric(txt,ref[task][k],stop)
        result=dict(correct=z['exact'],**z)
    return dict(record,**result)


def assess(folder,call_index,call_gold,language,tokfile,destination):
    identity=read(folder/'outputs.json')
    close=read(folder/'closing.json')
    need(pin(identity)==close['outputs'] and close['stamp']['full']==read(folder/'opening.json')['scope']['full'],'checkpoint')
    layout=read(HERE/'requests.json')
    need(close['inputs']==pin(layout),'workload')
    groups={}
    for job,invocation in zip(layout['jobs'],read(folder/'work.json'),strict=True):
        need(invocation['job']==job,'chronology')
        key=job['task']+'-'+job['arm']
        work=invocation['work']
        expected=layout['schedule'][job['task']][job['prompt']][job['group']]
        need(work['keys']==expected['keys'] and work['inputs']==expected['stored'],'input')
        groups.setdefault(key,[]).append((work['keys'],work['output_ids']))
    need(set(identity)==set(groups) and sum(v['count'] for v in identity.values())==1488,'condition roster')
    items={}
    for key,v in identity.items():
        file=folder/(key+'.private')
        x=read(file)
        need(pack(x)==file.read_bytes(),'canonical serialization')
        verified(x,key,groups[key],v,96 if key[0]=='H' else 48)
        items[key]=x
    # All output commitments checked before opening any development key.
    call=read(call_gold)
    need(pin(call)==read(call_index)['metadata'],'call key')
    ref={'M':{q['case']:q for q in call['dev']}}
    for k,title in [('P','phones'),('T','tags')]:
        gold=read(language/(title+'-judge.json'))
        index=read(HERE/'../speech_tasks'/(title+'-index.json'))
        need(pin(gold)==index['audit'] and hashlib.sha256(tokfile.read_bytes()).hexdigest()==index['tokenizer'],'source')
        ref[k]={q['case']:q['target'] for q in gold['dev']}
    tokenizer=Tokenizer.from_file(str(tokfile))
    results={}
    for key,raw in items.items():
        task=key[0]
        if task!='H':need(set(raw)==set(ref[task]),'answers')
        results[key]={k:score(task,k,v,tokenizer,ref) for k,v in raw.items()}
    with destination.open('xb') as out:out.write(pack(results)+b'\n')


if __name__=='__main__':
    need(len(sys.argv)==7,'judge16.py OUTPUTS CALL_INDEX CALL_GOLD VOICE_INPUTS TOKENIZER NEW_REPORT')
    assess(*map(Path,sys.argv[1:]))
