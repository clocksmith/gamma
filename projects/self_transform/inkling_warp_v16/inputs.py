"""A fixed private work queue for a resident assistant. Exclude the final answer key."""
from __future__ import annotations
import json
from pathlib import Path
import sys
from tokenizers import Tokenizer

from chronology import digest, packed, order, PERSONAL

HERE=Path(__file__).resolve().parent
V15=HERE.parent/'inkling_warp_v15'
SYS='<|message_system|><|content_text|>'
USER='<|message_user|><|content_text|>'
MODEL='<|message_model|><|content_text|>'
END='<|end_message|>'
TOKENIZER='b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'
ORIGINAL='177a3e6c218dae11f7c58efdb12ef19d736f4219fb0784c28a2614e1ca4730c6'
INSTRUCTION=('You are my local assistant. Read the current item and answer both questions independently. '
             'Follow my decisions in prior examples for this job when available. '
             'Use only the evidence in the item. Answer Yes or No in order. Do not perform any action.')


def title(row):
    return f"{row['title']}\n1. {row['questions'][0]}\n2. {row['questions'][1]}"


def inputs(token_file, path, mode, older=V15):
    assert mode in ('plain','cache','retrieve','smoke')
    assert digest(token_file.read_bytes())==TOKENIZER
    tok=Tokenizer.from_file(str(token_file))
    def enc(s):
        z=tok.encode(s,add_special_tokens=False).ids
        assert z and tok.decode(z,skip_special_tokens=False)==s
        return z
    source=(older/'preview/receipts/inputs.json').read_bytes()
    assert digest(source)==ORIGINAL
    base=json.loads(source)
    jobs=json.loads((HERE/'jobs.json').read_bytes())
    d={j['id']:j for j in jobs}
    tokens=base['grammar']['tokens']
    assert enc(' Yes')==[tokens['1']] and enc(' No')==[tokens['0']]
    grammar=dict(tokens=tokens,parts=[enc(MODEL+'1.'),enc('\n2.')],end=enc(END))
    role=enc(SYS+INSTRUCTION+END+SYS+'Thinking effort level: 0'+END)
    headers={k:enc(SYS+title(j)+END) for k,j in d.items()}
    jobs={k:digest(packed(v)) for k,v in d.items()}
    profile=digest(packed([role,grammar,jobs,TOKENIZER]))
    rows=json.loads((path/'stream.json').read_bytes())
    nearby=json.loads((path/'retrieval.json').read_bytes())
    ids={}
    cases=[];feedback=[]
    for i,(row,(turn,k,item_id)) in enumerate(zip(rows,order(),strict=True)):
        assert [row[j] for j in ('id','job','turn')]==[item_id,k,turn]
        assert row['text'] and '<|' not in row['text']
        text=title(d[k])+'\nItem: '+row['text']
        message=enc(USER+'Item: '+row['text']+END)
        assert len(message)<=128 and 0<len(headers[k])<112
        demo=[ids[q] for q in nearby[item_id][:4]]
        assert len(demo)==min(4,turn)
        assert all(j<i and j<320 and cases[j]['job']==k for j in demo)
        cases.append(dict(job=k,text=text,message=message,near=demo))
        if turn<PERSONAL:
            assert row['after'] in ('00','01','10','11')
            feedback.append(row['after'])
        else:
            assert 'after' not in row
        ids[item_id]=i
    assert len(cases)==480 and len(feedback)==320
    assert len({c['text'] for c in cases})==len(cases)
    if mode=='smoke':
        keep=[0,1,20,21,40,41]
        cases=[dict(cases[i],near=[]) for i in keep]
        feedback=[feedback[i] for i in keep[:4]]
    return dict(chat=base['chat'],recall=base['recall'],role=role,profile=profile,
                headers=headers,grammar=grammar,cases=cases,jobs=jobs,feedback=feedback,mode=mode)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions required')
    data=inputs(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
    out=packed(data)
    with Path(sys.argv[4]).open('xb') as f:f.write(out)
    print(data['mode'],len(data['cases']),len(out),digest(out))
