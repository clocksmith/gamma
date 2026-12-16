"""Recover open assistant proposals without retaining user text or target values."""
from collections import Counter, defaultdict
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import sys
from tokenizers import Tokenizer
import desk_text, field_kernel, answer_bits
from desks import DESKS, METHODS, TOKEN, inputs, key
from desk_full import alternatives
from desk_grade import compare
from desk_report import verified
from field_data import states
from recount import RAW, read


@contextmanager
def capture(module, operation):
    """Observe original fields without altering methods or tuning their settings."""
    rows=[]
    fn=getattr(module,operation)
    def record(*args):
        result=fn(*args)
        rows.append(result if operation=='fields' else result[1])
        return result
    setattr(module,operation,record)
    try:yield rows
    finally:setattr(module,operation,fn)


def pools(folder,features,generated,tokenizer):
    tasks=list(inputs(folder))
    ref={key(r['case']):r for r in json.loads((folder/'slot-judge.json').read_bytes())['dev']}
    arms=[d+'_'+m for d in DESKS for m in METHODS]
    _,grades=verified('desk01',arms)
    domains,source=alternatives(grades)
    assert ref.keys()==domains.keys() and sha256(tokenizer.read_bytes()).hexdigest()==TOKEN
    tok=Tokenizer.from_file(str(tokenizer))
    offers=defaultdict(dict)
    def record(uid,m,args):
        assert m not in offers[uid] and (uid in source[m][1])==(args==ref[uid]['args'])
        offers[uid][m]=args

    for r in read(RAW/'desk01.score.json'):
        a=r['arm']
        data=(generated/(a+'.private')).read_bytes()
        assert sha256(data).hexdigest()==r['output']
        known={q['case']:q for q in grades[a]}
        for k,v in json.loads(data).items():
            uid=key(k)
            ended=v[-1]==200010
            text=tok.decode(v[:-1] if ended else v,skip_special_tokens=False)
            g=compare(text,ended,ref[uid])
            assert g==known[uid]
            args=[[s.strip() for s in p.split('=')] for p in text.strip().split('|')[1:]] if g['valid'] else []
            record(uid,a.split('_')[1],args)

    h=states(folder,features)
    for i,n in enumerate((192,256)):
        with capture(desk_text,'fields') as log:
            r=desk_text.evaluate(folder,bool(i))
        assert r==read(RAW/'desk-text.json')['rows'][i] and len(log)==n+128*3
        for j,q in enumerate(r['outputs']):
            for b,m in enumerate(('free','path','typed')):
                record(q['id'],f'bio-{n}-{m}',log[n+3*j+b])

        with capture(field_kernel,'fields') as log:
            r=field_kernel.study(folder,h,bool(i))
        assert key(r)==key(read(RAW/'field.json')['results'][i]) and len(log)==n+4*128*4
        it=iter(log[n:])
        for a in r['arms']:
            for q in a['records']:
                for j in range(4):
                    record(q['case'],f"kernel-{n}-{a['method']}-{j}",next(it))
        assert next(it,None) is None

    with capture(answer_bits,'predict') as log:
        it=answer_bits.run(folder,features)
        for r,line in zip(it,(RAW/'answer-bits.jsonl').read_bytes().splitlines(),strict=True):
            old=json.loads(line)
            assert r['n']==old['n'] and r['outputs']==old['outputs'] and len(log)==128
            label='context' if r['look'] else 'plain'
            rows=[item for x in r['outputs'] for item in x['records']]
            for q,args in zip(rows,log,strict=True):
                record(q[0],f"{r['n']}-{label}-{r['method']}",args)
            log.clear()
    assert all(set(offers[u])==source.keys() for u in domains)
    return ref,source,offers


def pool(fields,values_only):
    z=Counter()
    for args in fields:z|=parts(args,values_only)
    return z


def parts(args,values_only):
    return Counter(y if values_only else (x,y) for x,y in args)


def limits(want,fields):
    assert want
    values=pool(fields,True)
    present=parts(want,False)&pool(fields,False)
    matched=Counter()
    for (k,v),n in present.items():matched[v]+=n
    return [len(want)-sum((c&values).values()) for c in (matched,parts(want,True))]


def score(*paths):
    refs,src,lists=pools(*paths)
    for u,ref in sorted(refs.items()):
        rows=[]
        for which in (True,False,None):
            fields=[q for m,q in lists[u].items() if which is None or (m in METHODS)==which]
            rows.append(limits(ref['args'],fields))
        yield [u,len(ref['args']),*rows]


if __name__=='__main__':
    print(json.dumps(list(score(*map(Path,sys.argv[1:]))),separators=(',',':')))
