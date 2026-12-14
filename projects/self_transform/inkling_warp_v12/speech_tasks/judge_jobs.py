"""Read both answer keys only after checking every frozen response.

No worker, model or training imports. All sequence results are represented by
opaque hashes and counts. The alignment script can be checked without text.
"""
from pathlib import Path
from collections import defaultdict
import json,sys,re,hashlib

HERE=Path(__file__).resolve().parent
TASKS=('phones','tags')
MODEL=('base','r4','fixed','retrieved')
OUTSIDE={'phones':('nearest',),'tags':('nearest','single','chain')}
END=200010


def need(condition,msg):
    if not condition:raise ValueError(msg)


def no_repeat(pairs):
    q=dict(pairs)
    need(len(q)==len(pairs),'duplicate key')
    return q


def read(file):
    return json.loads(file.read_bytes(),object_pairs_hook=no_repeat,
                      parse_constant=lambda s:need(False,s))


def digest(data):return hashlib.sha256(data).hexdigest()


def pack(x):
    return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()


def pin(x):return digest(pack(x))


def lev(a,b):
    # Independent dynamic programming. Distance counts insertion, substitution, deletion.
    d=[[i]+[None]*len(b) for i in range(len(a)+1)]
    d[0]=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        for j,y in enumerate(b,1):
            d[i][j]=min(d[i-1][j]+1,d[i][j-1]+1,d[i-1][j-1]+(x!=y))
    return d[-1][-1]


def metric(raw,target,complete):
    gold=target.split()
    need(gold and target==' '.join(gold),'canonical target')
    words=raw.split() if complete else []
    faithful=complete and raw==target
    return dict(terminated=complete,exact=complete and gold==words,literal=faithful,
            gold=len(gold),issued=len(words),distance=lev(gold,words),
            aligned=sum(a==b for a,b in zip(gold,words)),
            surface=digest(raw.encode()),norm=digest(' '.join(words).encode()),reference=digest(target.encode()))


def outputs(folder,task,arm,index):
    path=folder/task
    emitted=path/(arm+'.private')
    rec=read(path/(arm+'.json'))
    ids=read(emitted)
    need(pin(ids)==rec['sha'] and pack(ids)==emitted.read_bytes(),'sealed generation')
    need(arm==rec['arm'] and task==rec['task'] and len(ids)==rec['n']==48,'wrong arm')
    need(set(ids)=={x['case'] for x in index['visible']['dev']},'wrong requests')
    for x in ids.values():
        need(type(x) is list and 0<len(x)<=48 and END not in x[:-1] and
             (x[-1]==END or len(x)==48) and all(type(n) is int and 0<=n<200058 for n in x),'termination')
    need(sum(map(len,ids.values()))==rec['tokens'],'generation length')
    if arm in MODEL:
        for chunk in rec['batches']:
            need(pin({k:ids[k] for k in chunk['keys']})==chunk['output_ids'],'batch sha')
    return ids


def lookup(source,inputs,key,expected):
    """Full resource oracle. Query only the 48 selected spellings, after freezing."""
    word={q['text']:q['case'] for q in inputs['dev']}
    need(len(word)==48 and digest(source.read_bytes())==expected,'dictionary source')
    seen=defaultdict(set)
    for line in source.read_text().splitlines():
        pieces=line.split('#',1)[0].split()
        if len(pieces)<2:continue
        k=pieces[0].split('(',1)[0].lower()
        if k in word:seen[word[k]].add(' '.join(pieces[1:]))
    need(set(seen)==set(key),'dictionary membership')
    return sum(seen[x]=={key[x]} for x in key)


def run(worker,external,jobs,tokfile,source,dest):
    from tokenizers import Tokenizer
    need(read(worker/'closing.json')['whole']==read(worker/'opening.json')['whole'],'incomplete sweep')
    plans={}
    saved={}
    for task in TASKS:
        index=read(HERE/(task+'-index.json'))
        plans[task]=index
        need(index['tokenizer']==digest(tokfile.read_bytes()),'wrong tokenizer')
        for arm in MODEL+OUTSIDE[task]:
            folder=worker if arm in MODEL else external
            saved[task,arm]=outputs(folder,task,arm,index)
    tok=Tokenizer.from_file(str(tokfile))
    dest.mkdir()
    for task,index in plans.items():
        path=dest/task
        path.mkdir()
        examples=read(jobs/(task+'-inputs.json'))
        gold=read(jobs/(task+'-judge.json'))
        need(pin(examples)==index['inputs'] and pin(gold)==index['audit'],'grade files')
        key={v['case']:v['target'] for v in gold['dev']}
        need(len(key)==48,'gold')
        if task=='phones':
            matched=lookup(source,examples,key,index['sources']['cmudict.dict'])
            (path/'oracle.json').write_text(json.dumps(dict(correct=matched,n=len(key),
                 serialized_source_bytes=source.stat().st_size,sha=digest(source.read_bytes())),sort_keys=True)+'\n')
        for arm in MODEL+OUTSIDE[task]:
            seq=saved[task,arm]
            rows={}
            for k,ids in seq.items():
                term=ids[-1]==END
                shift=ids[:-1] if term else ids
                raw=tok.decode(shift,skip_special_tokens=False)
                need(digest(key[k].encode())==next(x['target'] for x in index['visible']['dev'] if x['case']==k),'gold key')
                rows[k]=dict(**metric(raw,key[k],term),tokens=len(ids),ids=pin(ids))
            result=dict(task=task,arm=arm,sha=pin(seq),requests=rows)
            (path/(arm+'-score.json')).write_text(json.dumps(result,sort_keys=True,indent=1)+'\n')


if __name__=='__main__':
    need(len(sys.argv)==7,'judge_jobs.py WORKER EXTERNAL JOBS TOKENIZER CMUDICT NEW_RESULTS')
    run(*map(Path,sys.argv[1:]))
