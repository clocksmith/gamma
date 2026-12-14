"""Build sealed development inputs. No numeric test value appears in a model query."""
from pathlib import Path
import json
from corpus import PREFACE,USER,END,MODEL,STOP,TK,digest
from read_cases import need,pin
import scenes
from check_policy import pointwise

COMMON=('Write only fn count(a,b) for an equipment library in Hemlock. Use integers, simple if and return. '
        'Syntax example: fn sample(a,b){if(a==b){return 5;}return 6;}\n')
TASK={
 'A':'Cedar desk. Both readings are present. Resolve the count for this purpose.\n',
 'B':'Vale desk. Add complete readings. A negative input means missing. Apply the policy for this record.\n',
 'AB':'Cedar and Vale desks. Resolve complete counts by purpose. A negative input means missing. Apply the policy for the record.\n'}
RULES={
 'A':('For sufficient spares use the greater. Guarantee only the smaller. For discrepancies return the '
      'absolute difference. Add separate consignments.\n'),
 'B':('Always return -9 when both inputs are missing. With one missing, suppress private information with -8, '
      'keep the available number for independent witnesses, flag an uncalibrated device with -3, or return 0 '
      'for a public preview.\n')}
LIMIT=96


def render(i=None,j=None):
    need(i is not None or j is not None,'empty policy')
    # Emit nested comparisons instead of relying on short-circuit semantics.
    head='fn count(a,b){'
    if j is not None:
        x,y=('-8','b','-3','0')[j],('-8','a','-3','0')[j]
        head+='if(a<0){if(b<0){return -9;}return '+x+';}if(b<0){return '+y+';}'
    tail=('if(a>b){return a;}return b;','if(a<b){return a;}return b;',
          'if(a>b){return a-b;}return b-a;','return a+b;')[3 if i is None else i]
    return head+tail+'}'


def solo(name,part):
    rows=getattr(scenes,name+'_'+part)
    for block,group in enumerate(rows):
        for tag,text in enumerate(group):
            pair=(tag,None) if name=='A' else (None,tag)
            yield dict(key=f'{name}-{part}-{block*4+tag:02d}',text=text,labels=pair)


def corpus():
    groups={k+'-'+p:list(solo(k,p)) for k in ('A','B') for p in ('FIT','DEV')}
    groups['AB-DEV']=[dict(key=f'AB-DEV-{n:02d}',text=a+'\n'+b,labels=(i,j))
                     for n,(i,j,a,b) in enumerate(scenes.JOINT)]
    need({x['labels'] for x in groups['AB-DEV']}=={(i,j) for i in range(4) for j in range(4)},'joint coverage')
    texts=[x['text'] for g in groups.values() for x in g]
    need(len(set(texts))==len(texts)==64,'duplicate')
    for items in groups.values():
        for x in items:
            need(pointwise(render(*x['labels']),*x['labels'])['passed'],'incorrect reference')
    return groups


def inputs(tok):
    data=corpus()
    train={}
    requests={}
    summary={}
    enc=lambda x:tok.encode(x).ids
    for name in ('A','B','AB'):
        if name!='AB':
            train[name]=[]
            for q in data[name+'-FIT']:
                ids=enc(PREFACE+USER+COMMON+TASK[name]+q['text']+END+MODEL)
                answer=render(*q['labels'])
                goal=enc(answer+END)
                need(goal[-1]==STOP and STOP not in goal[:-1] and
                     tok.decode(goal[:-1],skip_special_tokens=False)==answer,'goal')
                train[name].append(dict(case=q['key'],ids=ids,goal=goal))
        # Include one example per rule from the first fit block. Joint demonstrations remain separate.
        demos=''.join(skill+' '+q['text']+'\n'+render(*q['labels'])+'\n' for skill in name
                      for q in data[skill+'-FIT'][:4])
        out={}
        for method in ('base','rules','examples'):
            p=PREFACE+USER+COMMON+TASK[name]
            if method!='base':p+=''.join(RULES[k] for k in name)
            if method=='examples':p+='Examples:\n'+demos+'New report:\n'
            seqs={q['key']:enc(p+q['text']+END+MODEL) for q in data[name+'-DEV']}
            need(all(ids[:len(enc(p))]==enc(p) for ids in seqs.values()),'shared prefix')
            unique=len({tuple(v[:i+1]) for v in seqs.values() for i in range(len(v))})
            longest=max(map(len,seqs.values()))
            need(longest+LIMIT<=1024,'window')
            summary[name+'-'+method]=dict(prefix=len(enc(p)),times=len(seqs),longest=longest,nodes=unique,
                ids={k:dict(sha=pin(v),n=len(v)) for k,v in seqs.items()})
            out[method]=seqs
        requests[name]=out
    return data,train,requests,dict(vectors=pin(data),train={k:[dict(sha=pin(t),case=t['case'],n=len(t['ids']),
                              answer=len(t['goal'])) for t in v] for k,v in train.items()},requests=summary)


if __name__=='__main__':
    from tokenizers import Tokenizer
    import sys
    need(digest(Path(sys.argv[1]).read_bytes())==TK,'tokenizer')
    print(json.dumps(inputs(Tokenizer.from_file(sys.argv[1]))[3],sort_keys=True,indent=1))
