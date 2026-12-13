"""Pinned Inkling input and packed-prefix layout. Only development sources."""
import argparse
import json
from pathlib import Path
from tokenizers import Tokenizer

from panel import IDS,CODES,TOKENIZER,digest,load,question,sentences

MAX_NODES=800


def messages(tables,roster,part):
    if part=='retain':
        rows=json.loads(Path('retain.json').read_text())
        assert [q['id'] for q in rows]==['keep-%02d'%i for i in range(16)]
        return [question('Case: '+q['text']+'\nAnswer:', 'Answer the factual question. Reply YES or NO.') for q in rows]
    return [question(s) for s in sentences(tables,roster,part)]


def batches(text,tokenizer):
    group=[]
    nodes=set()
    for line in text:
        tokens=tokenizer.encode(line).ids
        assert 0<len(tokens)<512
        paths={tuple(tokens[:i]) for i in range(1,len(tokens)+1)}
        if len(nodes|paths)>MAX_NODES:
            yield group,len(nodes)
            nodes=set()
            group=[]
        group.append(tokens)
        nodes.update(paths)
    if group:
        yield group,len(nodes)


def layout(tables,roster,tokenizer):
    assert [tokenizer.encode(q).ids for q in CODES]==[[i] for i in IDS]
    result={}
    for part in ['fit','select','assess','retain']:
        test=messages(tables,roster,part)
        result[part]=[
            dict(n=len(rows),nodes=n,tokens=sum(len(q) for q in rows),
                 longest=max(map(len,rows)),sha256=digest(json.dumps(rows)))
            for rows,n in batches(test,tokenizer)]
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    args=p.parse_args()
    tok=args.root/'tokenizer.json'
    assert digest(tok.read_bytes())==TOKENIZER
    print(json.dumps(layout(*load(args.root),Tokenizer.from_file(str(tok))),indent=1))
