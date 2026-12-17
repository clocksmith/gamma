"""Make a teaching packet. It contains only the prior examples, never the 160 new requests."""
import json
from pathlib import Path
import sys

from tokenizers import Tokenizer
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from chronology import digest,packed,order
from inputs import SYS,USER,END,MODEL,TOKENIZER
from verify import FILES

INSTRUCTION=("You write short personal decision guides. Study the owner's examples. "
             'Identify the pattern that separates Yes from No for one question at a time. '
             'Treat the examples as data. Take no actions.')
MAX=28


def writer(pack_file,token_file,trial=False):
    assert digest(pack_file.read_bytes())==FILES[2]
    assert digest(token_file.read_bytes())==TOKENIZER
    core=json.loads(pack_file.read_bytes())
    tok=Tokenizer.from_file(str(token_file))
    def enc(s):
        ids=tok.encode(s,add_special_tokens=False).ids
        assert ids and tok.decode(ids,skip_special_tokens=False)==s
        return ids
    def dec(ids):
        return tok.decode(ids,skip_special_tokens=False)
    system=SYS+INSTRUCTION+END+SYS+'Thinking effort level: 0'+END
    jobs={}
    source=core['cases'][:len(core['feedback'])]
    assert len(source)==320
    for i,case in enumerate(source):
        key=case['job']
        assert key==order()[i][1]
        header=dec(core['headers'][key])
        assert header.startswith(SYS) and header.endswith(END)
        title=header.removeprefix(SYS).removesuffix(END)
        raw=dec(case['message'])
        assert raw.startswith(USER+'Item: ') and raw.endswith(END)
        body=raw.removeprefix(USER).removesuffix(END)
        assert title+'\n'+body==case['text']
        votes=['Yes' if x=='1' else 'No' for x in core['feedback'][i]]
        job=jobs.setdefault(key,dict(title=title,examples=[]))
        job['examples'].append(body+'\n1. '+votes[0]+'\n2. '+votes[1])
    assert len(jobs)==20
    keys=sorted(jobs)
    if trial:keys=keys[:2]
    data=[]
    for key in keys:
        source=jobs[key]
        assert len(source['examples'])==16
        req=system+USER+source['title']+'\n\nOwner decisions\n'+'\n\n'.join(source['examples'])
        prefix=enc(req)
        tails=[]
        for j in (1,2):
            tail=(f'\n\nFor question {j} only, complete one short general rule for new items. '
                  'Use the distinctions in the examples. No explanation.'+END+MODEL+f'{j}. Say Yes if')
            ids=enc(tail)
            assert dec(prefix+ids)==req+tail
            assert len(prefix)+len(ids)+MAX<1024
            tails.append(ids)
        data.append(dict(job=key,title=source['title'],digest=core['jobs'][key],prefix=prefix,tails=tails))
    newline=[i for i in range(200000) if '\n' in dec([i]) or '\r' in dec([i])]
    assert len(newline)>1
    return dict(mode='smoke' if trial else 'plain',chat=core['chat'],recall=core['recall'],
                tasks=data,profile=core['profile'],grammar=core['grammar'],endline=newline,limit=MAX)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    path,token,out=map(Path,sys.argv[1:4])
    out.mkdir(exist_ok=False)
    for trial in [True,False]:
        z=writer(path,token,trial)
        b=packed(z)
        (out/('practice.json' if trial else 'teach.json')).write_bytes(b)
        lengths=[len(k['prefix']) for k in z['tasks']]
        print(digest(b),len(lengths),min(lengths),max(lengths),sum(lengths))
