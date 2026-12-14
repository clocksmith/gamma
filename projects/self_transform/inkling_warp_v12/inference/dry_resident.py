"""Dry-run the fixed schedule against the original public records. No model or fabricated outcomes."""
from pathlib import Path
import json,sys,os
from read_cases import need,pin
import audit_functions as audit
import judge_resident as judge
import live_menu as menu
from run_resident import unpack
from functions_data import supports
from tokenizers import Tokenizer

def main():
    meta=audit.read('functions.json')
    from_token=supports(Tokenizer.from_file(os.environ['GEN_TOKENIZER']))
    need(from_token[2]==meta,'prompt identity')
    ref=audit.read('inference/full.json')
    root=Path('functions-run')
    store=menu.menu(root,'images.json')
    states=menu.states(store)
    need(set(states)==set(ref['roots']),'names')
    need(menu.schedule()==judge.trace(),'independent stream')
    emitted=[]
    read=set(('base','rank4','shots'))
    visited={}
    state=''
    early=0
    for j,(block,kind,code) in enumerate(menu.schedule(),1):
        if code=='F':
            need(state=='','non-root control')
        else:
            early+=int(state=='ABC' and code=='BC')
            need(state!=code,'empty change')
            state=code
        visited[code]=visited.get(code,0)+1
        name=code or 'base'
        if name not in read or kind=='time' or (code=='BC' and visited[code]==2):
            read.add(name)
            emitted.append(f'{j:03d}-{name}')
    need(early==5 and len(set(emitted))==len(emitted),'peel and visits')
    for k in ('q2','rank4'):
        _,info=unpack(k)
        need(info['decoded']==(64512 if k=='q2' else 258048),'decoded bytes')
    for k in ('base','shots','q2','rank4','sibling','real','cross','shift'):
        saved=audit.read(root/(k+'.json'))
        raw=audit.read(root/(k+'-scored.json'))
        n=audit.goals(k,saved,raw,meta['dev']['shots' if k=='shots' else 'base'])
        answers=judge.enrolled(saved['facts'],audit.read('retain.json'))
        need(len(answers)==(14 if k=='rank4' else 15) and n['end']==8,'known receipt')
    print(json.dumps(dict(covered=sorted(visited),moves=sum(visited.values())-visited['F'],peels=early,
          visits=emitted,reference_only=True),sort_keys=True,indent=1))

if __name__=='__main__':main()
