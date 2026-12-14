"""Native Inkling text, tool declaration, invocation and return. No actions are executed."""
import hashlib
import json
from pathlib import Path

TAG='<|message_model|>'
TEXT='<|content_text|>'
STOP='<|end_message|>'
DONE='<|content_model_end_sampling|>'
PREFACE='<|message_system|>'+TEXT+'Thinking effort level: 0'+STOP
INSTRUCTIONS=(' Continue with the tool if you are making progress. '
              'If you have stalled for the last two attempts, stop calling it and explain the problem.')
TEMPLATE='53a9035f3255945704b5857657cfb00c1165090c0641c4f782a0cbf268cc16dc'
def need(x,msg):
    if not x:raise ValueError(msg)

def compact(o):
    return json.dumps(o,separators=(',',':'),sort_keys=True,ensure_ascii=False)

def render(name,description,user,replies):
    spec=dict(name=name,description=description,parameters=dict(type='object',properties={}),type='function')
    decl='<|message_system|>tool_declare<|content_xml|>'+compact([spec])+STOP
    ask='<|message_user|>'+TEXT+user+INSTRUCTIONS+STOP
    call=name+'<|content_invoke_tool_json|>{"name":'+compact(name)+',"args":{}}'+STOP+DONE
    seq=decl+PREFACE+ask
    for reply in replies:
        seq+=TAG+call+'<|message_tool|>'+name+TEXT+reply+STOP
    # Condition on the assistant marker only. Do not supply a text type or a tool name.
    return seq+TAG,call

def cases(path='worlds.json'):
    out=[]
    for j,(code,name,desc,user,fmt,steps) in enumerate(json.loads(Path(path).read_text())):
        need(code==f'{j+1:02d}' and len(set(steps))==len(steps)==4 and fmt.count('{}')==1,'case')
        need(fmt.count('#')==int(j>=4),'nuisance')
        for b in range(2):
            values=(steps if b==(int(hashlib.sha256(code.encode()).hexdigest()[1],16)&1)
                    else [steps[0],steps[1],steps[1],steps[1]])
            feedback=[fmt.format(x).replace('#',str(i+1)) for i,x in enumerate(values)]
            msg,action=render(name,desc,user,feedback)
            out.append(dict(id=code+'ab'[b],question=msg,invocation=action))
    need(len({x['question'] for x in out})==len(out)==24,'roster')
    return out

def probes(tokenizer,case):
    def encode(s):return tokenizer.encode(s).ids
    h=encode(case['question'])
    call=encode(case['invocation'])
    text=encode(TEXT)
    need(encode(case['question']+case['invocation'])==h+call,'boundary')
    need(h[-1:]==encode(TAG) and len(text)==1 and text[0]!=call[0],'actions')
    need(call[-2:]==encode(STOP+DONE) and call[-2]==200010,'stop')
    need(len(h)+len(call)<=512,'long')
    return h,call,text[0]

def batch(tokenizer,duo):
    seqs=[]
    manifest=[]
    seen=set()
    for case in duo:
        h,a,t=probes(tokenizer,case)
        seqs.extend(h+a[:i] for i in range(len(a)))
        for n in range(1,len(h)+len(a)):seen.add(tuple((h+a)[:n]))
        manifest.append(dict(id=case['id'],text=t,invocation=a,words=len(h),
                         prompt=hashlib.sha256(compact(h).encode()).hexdigest()))
    need(len(seen)<=900,'tree limit')
    return seqs,manifest,len(seen)

def draft():
    from tokenizers import Tokenizer
    from batches import PIN
    import os
    need(hashlib.sha256((Path(os.environ['MODEL'])/'tokenizer.json').read_bytes()).hexdigest()==PIN,'tokenizer')
    tokenizer=Tokenizer.from_file(str(Path(os.environ['MODEL'])/'tokenizer.json'))
    seqs=cases()
    records=[]
    for j in range(0,len(seqs),2):
        _,m,n=batch(tokenizer,seqs[j:j+2])
        records.append(dict(index=j//2,nodes=n,records=m))
    print(json.dumps(dict(tokenizer=PIN,template=TEMPLATE,batches=records),indent=2,sort_keys=True))

if __name__=='__main__':draft()
