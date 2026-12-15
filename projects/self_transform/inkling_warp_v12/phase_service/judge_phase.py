"""Audit private sequences only after their public hashes have been committed."""
from pathlib import Path
import sys,json
from tokenizers import Tokenizer
from audit_rank import read,pin,require
from functions_data import supports
from grade_functions import score
from corpus import STOP

HERE=Path(__file__).resolve().parent
ARMS={'base','library','fused','idle','sibling','cross','real','shift','no-spin','no-wave','side','shots'}


def job(values,answers,work,expected,tokenizer):
    require(set(values)==set(expected) and len(values)==8 and pin(values)==answers==work['output_ids'],'output seal')
    out={}
    count=0
    for k,ids in values.items():
        require(type(ids)==list and 0<len(ids)<=96 and
                all(type(v) is int and 0<=v<200058 for v in ids),'id range')
        end=ids[-1]==STOP
        require(STOP not in ids[:-1] and (end or len(ids)==96),'inconsistent stop')
        text=tokenizer.decode(ids[:-1] if end else ids,skip_special_tokens=False)
        r=score(k,text,end)
        out[k]=dict(sha=pin(ids),n=len(ids),ended=end,parsed=r['raw']['parse'],hits=r['raw']['hits'],
                    native=r['success'],converted=r['semantic'],semantic_hits=r['converted']['hits'])
        count+=len(ids)
    require(count==work['emitted'],'token count')
    return out


def run(folder,model):
    folder=Path(folder)
    tok=Tokenizer.from_file(model)
    _,requests,info=supports(tok)
    require(info==read(HERE/'../generation/functions.json'),'development inputs')
    manifest=read(HERE/'phase-session/closing.json')['output']
    require(set(manifest)==ARMS=={p.stem for p in folder.glob('*.private')},'arms')
    report={}
    for arm in sorted(ARMS):
        answers=read(folder/(arm+'.private'))
        work=read(HERE/'phase-session'/(arm+'.json'))['work']
        prompts=requests['shots' if arm=='shots' else 'base']
        order=sorted(prompts,key=lambda k:(len(prompts[k]),k))
        require(order==work['keys'] and pin([prompts[k] for k in order])==work['inputs'],'prompt identity')
        report[arm]=job(answers,manifest[arm],work,prompts,tok)
    return report


if __name__=='__main__':
    print(json.dumps(run(*sys.argv[1:]),indent=1,sort_keys=True,allow_nan=False))
