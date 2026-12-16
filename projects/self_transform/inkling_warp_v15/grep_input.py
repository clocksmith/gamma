"""Construct open support examples and a synthetic project conversation. No real sessions."""
from hashlib import sha256
from pathlib import Path
import json
from desks import USER,MODEL,END,SYS,TOKEN,key
from mask import check

LABELS='ABCDEF'
KEY=(
    'Plan a single Grep request. Return one letter. '
    'A immediate files, case sensitive. B immediate files, ignore case. '
    'C include subfolders, case sensitive. D include subfolders, ignore case. '
    'E clarify missing search term. F decline unsupported depth. '
    'Only the current request supplies a term. Case folding means ignore case. '
)
OLD='This version always reads subfolders. Decline a request limited to immediate files.'
NEW='This version supports both depths. Honor the requested depth.'
SETTINGS=END+SYS+'Thinking effort level: 0'+END
FLAGS=[OLD,NEW]


def expected(row,version):
    _,path,term,deep,loose=row
    if term is None:return 'E'
    if not deep and version==0:return 'F'
    return LABELS[int(deep)*2+int(loose)]


def history(tok):
    # A fixed editorial conversation. No paths, tags or test cases are present.
    source=SYS+'Help review these draft exhibition labels. Remember project details across turns.'+SETTINGS
    source+=USER+'The approved archive letter is C. Keep this for later.'+END+MODEL+'The archive letter is C.'+END
    things=['ceramic tile','bronze buckle','woven panel','glass bead','watercolor','field sketch',
            'photograph','paper model','wooden chair','marble sample','printed map','stone relief']
    places=['west gallery','atrium','archive','central hall','south passage','entrance','design wing']
    verbs=['revise the opening line','suggest a label','write a short caption','draft an inventory note']
    for n in range(84):
        thing=things[n%len(things)]
        hall=places[n%len(places)]
        year=1901+(n*17)%95
        q=f'For object {n+1}, {verbs[(n//3)%4]} about the {thing} made in {year} now in the {hall}.'
        a=f'Object {n+1}. This {thing} dates from {year}. See it in the {hall}.'
        source+=USER+q+END+MODEL+a+END
        if len(tok.encode(source,add_special_tokens=False).ids)>=3020:break
    source+=USER+'The approved shelf letter is D.'+END+MODEL+'I have noted the shelf letter.'+END
    return source


def create(tok,path):
    enc=lambda x:tok.encode(x,add_special_tokens=False).ids
    rows=json.loads(path.read_bytes())
    check(len(rows)==18 and len({r[0] for r in rows})==18,'support')
    labels=[enc(x) for x in LABELS]
    check(all(len(x)==1 for x in labels),'single letter')
    ids=[x[0] for x in labels]
    role=lambda ver:SYS+KEY+FLAGS[ver]+SETTINGS
    request=lambda item:USER+item[0]+END+MODEL
    shots=[0,1,6,7]
    def demos(v,panel):return ''.join(request(rows[i])+expected(rows[i],v)+END for i in panel)
    study=[]
    for i,item in enumerate(rows):
        study.append(dict(case='support'+str(i),ids=enc(role(1)+request(item)),
                          goal=enc(expected(item,1)+END)))
    return dict(letters=ids,old=[2,3,4,5],new=[0,1,2,3,4],roles=[enc(role(v)) for v in (0,1)],
                examples=[enc(demos(v,shots)) for v in (0,1)],all_examples=[enc(demos(v,range(18))) for v in (0,1)],
                support=study,history=enc(history(tok)),
                recall=[enc(USER+'What is the approved '+k+' letter? Answer with one letter.'+END+MODEL)
                        for k in ('archive','shelf')])


if __name__=='__main__':
    import sys
    from tokenizers import Tokenizer
    p=Path(sys.argv[1])
    check(sha256(p.read_bytes()).hexdigest()==TOKEN,'tokenizer')
    v=create(Tokenizer.from_file(str(p)),Path('scope.inputs'))
    print(key(v),len(v['history']),v['letters'],[len(z) for z in v['roles']],[len(z) for z in v['examples']])
