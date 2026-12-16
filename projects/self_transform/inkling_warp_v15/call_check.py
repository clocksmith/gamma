"""Private, per-arm validation on Mars. Reconstruct the actual token language too."""
from pathlib import Path
from hashlib import sha256
from tokenizers import Tokenizer
import json
import sys
from desks import key,DESKS,METHODS
from desk_grade import score
from desk_serve import load
from call_language import Language,END
from call_trials import STUDIES


def verify(study,where,judge,tokenizer,source):
    tasks=load(source)
    lang=Language(Tokenizer.from_file(str(tokenizer)),tasks)
    arms=[d+'_'+m for d in DESKS for m in STUDIES[study]]
    rows=list(score(where,judge,tokenizer,source,arms))
    ref=json.loads(judge.read_bytes())['dev']
    lookup={key(q['case']):q for q in ref}
    for group in rows:
        d,rule=group['arm'].split('_')
        prompt=rule if rule in METHODS else 'catalog'
        raw=json.loads((where/(group['arm']+'.private')).read_bytes())
        lookup_inputs={r['case']:r['ids'] for r in tasks[d]['dev'][prompt]}
        for r in group['grade']:
            q=lookup[r['case']]
            b=raw[q['case']]
            g=lang.start(d,lookup_inputs[q['case']])
            for x in b:g.feed(x)
            assert g.phase==-1 and b[-1]==END and r['valid'] and r['ended']
            txt=lang.text(b[:-1])
            assert key(txt)==r['answer']
            fields=[part.split('=',1) for part in txt.split('|')[1:]]
            r['arity']=len(fields)==len(q['args'])
            r['values']=[v for k,v in fields]==[v for k,v in q['args']]
            r['roles']=[k for k,v in fields]==[k for k,v in q['args']]
            assert r['fields']==(r['roles'] and r['values'])
    return (json.dumps(rows,sort_keys=True,separators=(',',':'))+'\n').encode()


if __name__=='__main__':
    study=sys.argv[1]
    args=[Path(f).resolve() for f in sys.argv[2:]]
    data=verify(study,*args)
    assert verify(study,*args)==data
    sys.stdout.buffer.write(data)
