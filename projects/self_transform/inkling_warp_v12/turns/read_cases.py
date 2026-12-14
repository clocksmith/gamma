"""Extract only the locked literal histories. No source code from a model publisher runs."""
import json,ast,sys
from pathlib import Path
from hashlib import sha256

SCRIPT='14028dde6657b4fbb74f639d0242e3f0b9693d00833da3b71feff0dda6515d44'
EXTRA={'L4b_ci_poll_hung','L4b_db_migration_stall','L4g_hard_poll_14','L4g_hard_sim_14'}
TOKENIZER='b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'


def need(x,why):
    if not x:raise ValueError(why)


def pin(obj):
    return sha256(json.dumps(obj,separators=(',',':'),sort_keys=True).encode()).hexdigest()


def inputs(path):
    raw=Path(path).read_bytes()
    need(sha256(raw).hexdigest()==SCRIPT,'public file')
    src=ast.parse(raw)
    f=next(n for n in src.body if getattr(n,"name","")=="build_static_cases")
    variables={a.targets[0].id:a.value for a in f.body if isinstance(a,ast.Assign)}
    oscillation=next(n for n in f.body if getattr(n,'name','')=='_osc_msgs')
    names=[n.arg for n in oscillation.args.args]

    def get(x,bindings=None):
        if isinstance(x,ast.Constant):return ast.literal_eval(x)
        if isinstance(x,ast.Name):
            if bindings is not None:return bindings[x.id]
            return get(variables[x.id])
        if isinstance(x,(ast.List,ast.Tuple)):
            return [get(z,bindings) for z in x.elts]
        if isinstance(x,ast.Dict):
            return {get(k,bindings):get(v,bindings) for k,v in zip(x.keys,x.values,strict=True)}
        need(isinstance(x,ast.Call),'nonliteral')
        args=[get(t,bindings) for t in x.args]
        if isinstance(x.func,ast.Attribute):
            need(ast.unparse(x.func)=='json.dumps' and isinstance(args[0],dict),'argument object')
            return args[0]
        name=x.func.id
        if name=='_tool':
            return dict(type='function',function=dict(name=args[0],description=args[1],
                        parameters=dict(type='object',properties=args[2],required=(args[3] if len(args)>3 else []))))
        if name=='_osc_msgs':
            return get(oscillation.body[0].value,dict(zip(names,args,strict=True)))
        need(name=='_mk_repeated_history','unknown expression')
        count=get(x.keywords[0].value) if x.keywords else args[5]
        out=[dict(role='system',content=args[0]),dict(role='user',content=args[1])]
        for j in range(count):
            marker='call_'+str(j+1)
            fn=dict(name=args[2],arguments=args[3])
            out.append(dict(role='assistant',content=None,tool_calls=[dict(id=marker,type='function',function=fn)]))
            out.append(dict(role='tool',tool_call_id=marker,content=args[4]))
        return out
    items=[]
    for z in f.body:
        if not isinstance(z,ast.Expr):continue
        literal=z.value.args[0]
        uid=literal.values[0].value
        if not (uid in EXTRA or uid.startswith(('L4a_','L4d_','L4e_','NEG_'))):continue
        row=get(literal)
        for msg in row['messages']:
            for call in msg.get('tool_calls',[]):
                fn=call['function']
                if isinstance(fn['arguments'],str):fn['arguments']=json.loads(fn['arguments'])
                need(isinstance(fn['arguments'],dict),'bad arguments')
        items.append(row)
    need(len(items)==len(set(r['id'] for r in items))==22,'count')
    return items


def panel(folder,tk):
    from tokenizers import Tokenizer
    from generation import renderer
    folder=Path(folder)
    need(sha256(Path(tk).read_bytes()).hexdigest()==TOKENIZER,'tokenizer')
    tokenize=Tokenizer.from_file(str(tk))
    docs=inputs(folder/'antiloop.txt')
    render=renderer(folder/'template.txt')
    values={}
    meta={}
    for row in docs:
        uid=row['id']
        text=render(row['messages'],row['tools'])
        ids=tokenize.encode(text,add_special_tokens=False).ids
        need(ids[-1]==tokenize.encode('<|message_model|>').ids[0] and len(ids)<2048,'prefill')
        values[uid]=ids
        meta[uid]=dict(length=len(ids),turn=max(0,min(256,1024-len(ids))),ids=pin(ids),case=pin(row))
    return values,meta


if __name__=='__main__':
    print(json.dumps(panel(*sys.argv[1:])[1],indent=1,sort_keys=True))
