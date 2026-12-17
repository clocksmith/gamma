"""Build public worker inputs, with no references to the scoring data."""
import json
from pathlib import Path
import sys
from tokenizers import Tokenizer
from pack import HERE, checked
sys.path.insert(1, str(HERE.parent/'step1'))
from history import USER, SYS, END, MODEL

REQUESTS='8a95451f32327323bf42a7d9e75078e96df65641d9e8294e88cd9e4d1bb2984b'
TOKENIZER='b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'
SEARCH=('Plan a single Grep request. Return one letter. '
        'A immediate files, case sensitive. B immediate files, ignore case. '
        'C include subfolders, case sensitive. D include subfolders, ignore case. '
        'E clarify missing search term. F decline unsupported depth. '
        'Only the current request supplies a term. Case folding means ignore case. '
        'This version supports both depths. Honor the requested depth.')


def support():
    # Public training demonstrations, no development answers.
    src=HERE/'examples'
    words=json.loads(checked(src/'train-prompts.json','fd12155d1cad991b05d2e3584d1e2345c303d7839444c6ba37fe6d79f9050330'))
    answers=json.loads(checked(src/'train-answers.json','9e9b8800ad4b47162c6cf1c70fb9868733214a8922755ae5ff51cc5d772ee534'))
    search=json.loads(checked(HERE/'../scope.inputs','4fd23047503208f25ba761059cbcd32ca3bc2e63b5dda0be29b457d4ced3027d'))
    return dict(code=[(q['prompt'],answers[q['id']]) for q in words],
                search=[(q,'E' if word is None else 'ABCD'[2*deep+insensitive]) for q,_,word,deep,insensitive in search])


def make(path):
    tok=Tokenizer.from_str(checked(path,TOKENIZER).decode())
    def enc(x):
        words=tok.encode(x,add_special_tokens=False).ids
        assert tok.decode(words,skip_special_tokens=False)==x
        return words
    requests=json.loads(checked(HERE/'requests.json',REQUESTS))
    prev=json.loads(checked(HERE/'../step1/receipts/inputs.json',
                    'e3e4d0d3692926fa70709617d5b6e0ed3759a81f1d7e54d49f06865c218e8e52'))
    effort=SYS+'Thinking effort level: 0'+END
    task=lambda text:enc(USER+text+END+MODEL)
    cases=[]
    for q in requests:
        assert set(q)=={'search','code','id','name'}
        assert all('<|' not in s for s in q.values())
        cases.append(dict(id=q['id'], **{k:dict(text=q[k],ids=task(q[k])) for k in ('search','code')}))
    training=support()
    assert all(q[k] not in {t for t,_ in training[k]} for q in requests for k in training)
    profiles={}
    for k,examples in training.items():
        demo=[dict(text=q,ids=task(q)+enc(a+END)) for q,a in examples]
        fixed=[0,1,2,3] if k=='code' else [0,1,6,7]
        profiles[k]=dict(demo=demo,fixed=fixed,role=enc((SYS+SEARCH+END if k=='search' else '')+effort))
    assert enc(END)==[200010] and [enc(c) for c in 'ABCDE']==[[n] for n in range(32,37)]
    return dict(chat=prev['chats'][0],recall=prev['recall'],grammar=prev['grammar'],
                cases=cases,profiles=profiles)


if __name__=='__main__':
    if not __debug__: raise SystemExit('Checks required')
    raw=json.dumps(make(Path(sys.argv[1])),separators=(',',':'),ensure_ascii=False,sort_keys=True)
    with Path(sys.argv[2]).open('x') as out:out.write(raw)
