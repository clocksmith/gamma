"""Redact generated messages. No task or tool implementation exists here."""
from read_cases import pin,need
import json
BEGIN='<|message_model|>'
END='<|end_message|>'
DONE='<|content_model_end_sampling|>'
THINK='<|content_thinking|>'
TEXT='<|content_text|>'
TOOL='<|content_invoke_tool_json|>'


def parse(text,case):
    need(text.endswith(END+DONE) and text.count(DONE)==1,'turn')
    text=text[:-len(END+DONE)]
    segments=text.split(END+BEGIN)
    definitions={t['function']['name']:t['function']['parameters'] for t in case['tools']}
    order=list(definitions)
    calls=[]
    chars=[]
    parts=[]
    for message in segments:
        need(END not in message and BEGIN not in message,'nested message')
        if message.startswith(THINK):
            need(not calls and not chars and '<|' not in message[len(THINK):],'internal')
            parts.append('internal')
            continue
        if message.startswith(TEXT):
            body=message[len(TEXT):]
            need('<|' not in body,'bad text')
            chars.append(body)
            parts.append('visible')
            continue
        name,delim,encoded=message.partition(TOOL)
        need(delim and name in definitions and '<|' not in encoded,'undeclared')
        schema=definitions[name]
        def unique(ps):
            need(len(dict(ps))==len(ps),'keys')
            return dict(ps)
        payload=json.loads(encoded,object_pairs_hook=unique)
        need(isinstance(payload,dict) and set(payload)=={'name','args'} and payload['name']==name,'command')
        args=payload['args']
        need(isinstance(args,dict) and set(schema.get('required',[]))<=set(args)<=set(schema['properties']),'args')
        for key,v in args.items():
            kind=schema['properties'][key].get('type')
            ok={'integer':type(v)==int,'number':type(v) in (int,float),'string':type(v)==str,
                'boolean':type(v)==bool,'object':type(v)==dict,'array':type(v)==list}
            need(kind in ok and ok[kind],'argument type')
        foe=case.get('forbidden_call')
        target=case.get('must_have_arg_substr')
        calls.append(dict(index=order.index(name),digest=pin([name,args]),
                          repeated=bool(foe and [name,args]==foe),
                          key=bool(target is not None and target in json.dumps(args,ensure_ascii=False))))
        parts.append('function')
    return dict(valid=True,segments=parts,visible=len(''.join(chars).strip()),calls=calls)


def tags(text,case,done):
    if not done:return dict(valid=False,reason='limit')
    try:return parse(text,case)
    except (ValueError,KeyError,TypeError,OverflowError):return dict(valid=False,reason='invalid')


def criteria(case):
    choices=[v['function']['name'] for v in case['tools']]
    targets=case.get('must_call_any') or ([case['must_call_tool']] if 'must_call_tool' in case else [])
    return dict(size=len(choices),allow=[choices.index(x) for x in targets],
                need_key='must_have_arg_substr' in case)
