"""Post hoc first-token audit. Keep generated token arrays on the inference host."""
from pathlib import Path
import sys,hashlib,json


def read(p):return json.loads(Path(p).read_text())
def key(x):return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def need(x):
    if not x:raise ValueError('first-token evidence')


def extract(location,tokenizer):
    from tokenizers import Tokenizer
    t=Tokenizer.from_file(str(tokenizer))
    rows={}
    for path in sorted(location.glob('*.private')):
        scores=read(path.with_name(path.stem+'-scored.json'))
        ids=read(path)
        need(set(scores)==set(ids))
        saved={}
        for k,v in ids.items():
            d=key(v)
            need(v and d==scores[k]['sha'])
            saved[k]=[v[0],t.decode(v[:1]),d]
        rows[path.stem]=saved
    return rows


def count(blob,root,other):
    methods=read('micro-judgment.json')['arms']
    need(set(blob['small'])==set(methods) and set(blob['large'])=={'base','sibling','q2','rank4','teacher'})
    print('# First token in unrestricted generation\n')
    print('After seeing that none of the compressed fits produced a complete answer, we checked how early the divergence was visible. The native grammar starts with fn. Def starts a Python-style declaration and an opening parenthesis does not introduce a native definition. Same counts byte-identical sequences of IDs against base. This is descriptive, with no prefix intervention or model refit.\n')
    print('| Run | Method | fn | def | Open parenthesis | Other | Same as base |')
    print('|---|---|---:|---:|---:|---:|---:|')
    source=blob['small']['base']
    for name,folder in [('small',root),('large',other)]:
        for label,entries in blob[name].items():
            checks=read(folder/(label+'-scored.json'))
            need(set(entries)==set(checks)==set(source) and len(checks)==8)
            tokens=[]
            for k,(idx,text,dig) in entries.items():
                need(dig==checks[k]['sha'] and type(idx)==int and 0<=idx<200058)
                need({7:'(',1719:'def',3446:'fn'}.get(idx,text)==text)
                tokens.append(text)
            n=[tokens.count(w) for w in ('fn','def','(')]
            print('|',name,'|',label,'|',' | '.join(map(str,n)),f"| {8-sum(n)} | {sum(v[2]==source[k][2] for k,v in entries.items())} |")


if __name__=='__main__':
    if sys.argv[1:]:
        small,large,tok=map(Path,sys.argv[1:])
        original=extract(large,tok)
        print(json.dumps(dict(small=extract(small,tok),large={k:original[k] for k in ('base','sibling','q2','rank4','teacher')}),sort_keys=True,indent=1))
    else:count(read('entry_tokens.json'),Path('micro-run'),Path('../generation/functions-run'))
