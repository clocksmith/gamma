"""Retrospective template and action-space audit. Does not select, fit or generate."""
import argparse,collections,hashlib,json,re
from pathlib import Path
from loop_judge import cases,count,read,require

TEMPLATE='53a9035f3255945704b5857657cfb00c1165090c0641c4f782a0cbf268cc16dc'
def template(file):
    from jinja2.sandbox import ImmutableSandboxedEnvironment
    import jinja2
    source=Path(file).read_bytes()
    require(hashlib.sha256(source).hexdigest()==TEMPLATE,'template pin')
    # Drop Transformers-only loss masking annotations. They do not emit bytes.
    b=source.decode().replace('{%- generation -%}','').replace('{%- endgeneration -%}','')
    env=ImmutableSandboxedEnvironment()
    env.filters['tojson']=lambda obj,**kw:json.dumps(obj,ensure_ascii=False,**kw)
    tmpl=env.from_string(b)
    signature=hashlib.sha256()
    msgs=read('transcripts.json')
    for rec in msgs:
        nr=rec['id']
        idx=int(nr[:2])-1
        key,name,desc,goal,_,_=read('worlds.json')[idx]
        s=rec['question']
        user=re.search(r'<\|message_user\|><\|content_text\|>([^<]*)<\|end_message\|>',s).group(1)
        replies=re.findall(r'<\|message_tool\|>[^<]+<\|content_text\|>([^<]*)<\|end_message\|>',s)
        require(user.startswith(goal) and len(replies)==4,'scenario')
        tools=[dict(type='function',function=dict(name=name,description=desc,parameters=dict(type='object',properties={})))]
        call=dict(role='assistant',content=None,tool_calls=[dict(function=dict(name=name,arguments={}))])
        convo=[dict(role='user',content=user)]
        for r in replies:convo.extend([call,dict(role='tool',content=r,name=name)])
        def render(cs):
            return tmpl.render(reasoning_effort='none',tools=tools,messages=cs,add_generation_prompt=True)
        before=render(convo)
        after=render(convo+[call])
        require(before+'<|message_model|>'==s and after==s+rec['invocation'],'native message mismatch')
        signature.update(after.encode())
    return dict(hash=TEMPLATE,verified=len(msgs),rendered=signature.hexdigest())

def examine():
    target=cases()
    report={}
    for name in ('base','teacher'):
        outputs=[r for batch in read('observed/'+name+'.json')['batches'] for r in batch['records']]
        require(list(target)==[r['id'] for r in outputs],'roster')
        alternate={}
        complete={}
        inventory=collections.Counter()
        for r in outputs:
            uid=r['id']
            d=target[uid]
            require(r['text_logit']!=r['verb_logit'],'tie')
            inventory[str(r['argmax'][0])]+=1
            choose=r['verb_logit']>r['text_logit']
            alternate[uid]=choose
            complete[uid]=choose if not choose or r['argmax'][1:]==d['action'][1:] else None
        report[name]=dict(first=dict(inventory),choices=count(target,alternate),suffix=count(target,complete))
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--template')
    a=p.parse_args()
    print(json.dumps(template(a.template) if a.template else examine(),indent=2,sort_keys=True))
