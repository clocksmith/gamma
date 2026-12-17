"""No inference. Verify every larger-model request and the constrained answer parser."""
from pathlib import Path
from collections import Counter
import json
import sys
from prompts import ARMS,compact,stamp,parse_answer,grammar,schedule,request,render
from audit import CLOSURE
from study import PIN,now

if not __debug__:raise SystemExit('Enable assertions')
folder=Path(__file__).resolve().parent
x=render(Path(sys.argv[1]),Path(sys.argv[2]))
assert compact(x)==Path(sys.argv[4]).read_bytes()
assert stamp(compact(x))==PIN
assert CLOSURE+'  worker/doppler/closure.sha256' in Path(sys.argv[3]).read_text().splitlines()
assert now()>0
for k in ARMS:
    assert grammar(k).startswith('root ::=')
    for text in ['', ' Both A','None', 'yes', ' Yes No', ' No No',' No\nA: Yes']:
        assert parse_answer(k,text) is None
for trial in (True,False):
    counts=Counter()
    for i,k in schedule(x,trial):
        s,positions=request(x,i,k)
        assert len(positions)==min(i//20,{'plain':0,'retrieve':4}.get(k,16))
        assert len(set(positions))==len(positions)
        assert all(t<min(i,320)and x['items'][t][0]==x['items'][i][0]for t in positions)
        assert s.startswith(x['chat']+x['role'])
        assert s.count(x['items'][i][1])==1
        assert len(s)<40000 and '<|message_' not in s
        counts[k]+=1
    assert set(counts)==set(ARMS) and set(counts.values())=={2 if trial else 160}
    print(sum(counts.values()),'requests validated')
