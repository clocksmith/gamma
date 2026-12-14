"""Independent grading of the recorded greedy answers. Use only inert text and a bounded parser."""
from __future__ import annotations
from pathlib import Path
import sys,json
from read_cases import need,pin
from policy_data import inputs,LIMIT,TK,digest,STOP
from check_policy import audit

ARMS=tuple(skill+'-'+arm for skill in ('A','B','AB') for arm in ('base','rules','examples'))+(
      'A-lora','AB-lora-A','B-lora','AB-lora-B','AB-lora-AB','AB-lora-BA')


def grade_one(case,ids,tok):
    need(0<len(ids)<=LIMIT and all(type(x)==int and 0<=x<200058 for x in ids) and STOP not in ids[:-1],'tokens')
    ended=ids[-1]==STOP
    need(ended or len(ids)==LIMIT,'early stop')
    body=tok.decode(ids[:-1] if ended else ids,skip_special_tokens=False)
    return dict(n=len(ids),sha=pin(ids),**audit(body,ended,*case['labels']))


def score(folder,arm,tok,data,requests):
    skill,_,which=arm.partition('-')
    ref=requests[skill][which if which in ('rules','examples') else 'base']
    raw=json.loads((folder/(arm+'.private')).read_bytes())
    record=json.loads((folder/(arm+'.json')).read_bytes())
    cases={r['key']:r for r in data[skill+'-DEV']}
    need(set(raw)==set(cases)==set(ref) and pin(raw)==record['outputs'],'coverage')
    done=set()
    for piece in record['batches']:
        keys=piece['keys']
        need(not set(keys)&done and len(keys)==len(set(keys))==8,'unique request')
        done.update(keys)
        need(pin([ref[k] for k in keys])==piece['inputs'] and
            pin({k:raw[k] for k in keys})==piece['output_ids'],'hash')
    need(done==set(cases),'all batches')
    return {key:grade_one(cases[key],v,tok) for key,v in raw.items()}


def main(argv):
    from tokenizers import Tokenizer
    mode,folder,file=argv
    p=Path(folder)
    need(mode in ('--score','--progress') and digest(Path(file).read_bytes())==TK,'invocation')
    tok=Tokenizer.from_file(file)
    data,_,requests,summary=inputs(tok)
    need(json.loads(Path('policies.json').read_bytes())==summary,'manifest')
    for arm in ARMS:
        if mode=='--progress' and not (p/(arm+'.json')).exists():continue
        v=score(p,arm,tok,data,requests)
        if mode=='--score':
            target=p/(arm+'-judged.json')
            blob=json.dumps(v,sort_keys=True,indent=1)+'\n'
            if target.exists():need(target.read_text()==blob,'changed')
            else:target.write_text(blob)
        print(arm,len(v),'ended',sum(a['ended'] for a in v.values()),
              'valid',sum(a['raw']['valid'] for a in v.values()),
              'correct',sum(a['correct'] for a in v.values()),'recoverable',sum(a['recoverable'] for a in v.values()))


if __name__=='__main__':main(sys.argv[1:])
