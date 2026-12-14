"""Pure data extraction. Hash the input before parsing it. No model call or execution."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile
from io import BytesIO
from textwrap import dedent
import json,difflib,ast,gzip,sys

HE='b796127e635a67f93fb35c04f4cb03cf06f38c8072ee7cee8833d7bee06979ef'
QB='0926648bc8bb4a027428785c5fbb8e36acae4555e4beec181934859d53298c62'
TK='b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'
SYS='<|message_system|><|content_text|>'
END='<|end_message|>'
PREFACE=SYS+'Thinking effort level: 0'+END
USER='<|message_user|><|content_text|>'
MODEL='<|message_model|><|content_text|>'
STOP=200010
PUB='QuixBugs-4257f44b0ff1181dedaedee6a447e133219fcebf/'


def require(v,why):
    if not v:raise ValueError(why)


def digest(raw):
    return sha256(raw).hexdigest()


def pin(o):
    return digest(json.dumps(o,separators=(',',':'),sort_keys=True).encode())


def load(data,key):
    raw=Path(data).read_bytes()
    require(digest(raw)==key,'source')
    return raw


def solved(tok,raw):
    tasks=[json.loads(s) for s in gzip.decompress(raw).splitlines()]
    require(len(tasks)==164 and len({v['task_id'] for v in tasks})==164,'HumanEval')
    tasks.sort(key=lambda d:digest(('IW12/solution/'+d['task_id']).encode()))
    accepted=[]
    for r in tasks:
        q=r['prompt'];answer=r['canonical_solution']
        try:ast.parse(q+answer)
        except SyntaxError:continue
        if '<|' in q+answer:continue
        instruction=('Complete the following Python function. Return the entire given code and '
                     'its implementation as plain Python, without fences or explanation.\n')
        before=PREFACE+USER+instruction+q+END+MODEL
        lead=before+q.rstrip()
        total=(before+q+answer).rstrip()
        pieces=tok.encode(total)
        start=len(tok.encode(lead).ids)
        require(pieces.ids[:start]==tok.encode(lead).ids,'split token')
        suffix=pieces.ids[start:]
        if len(suffix)<2 or len(pieces.ids)>448:continue
        require(max(suffix)<200000,'control')
        accepted.append((r['task_id'],pieces.ids[:start],suffix))
    require(len(accepted)>=104,'too few solutions')
    return accepted


def first(z,name):
    tree=ast.parse(z.read(name).decode('utf-8'))
    part=next((v for v in tree.body if isinstance(v,ast.FunctionDef)),None)
    if not part:return []
    return [x for x in ast.unparse(part).splitlines() if x]


def repairs(tok,raw):
    out=[]
    with ZipFile(BytesIO(raw)) as z:
        for path in sorted(z.namelist()):
            if not path.startswith(PUB+'python_programs/') or not path.endswith('.py'):continue
            basename=Path(path).stem
            if basename.endswith('_test') or basename.startswith('_'):continue
            corrected=path.replace('/python_programs/','/correct_python_programs/')
            if corrected not in z.namelist():continue
            w,v=first(z,path),first(z,corrected)
            parts=[p for p in difflib.SequenceMatcher(None,w,v).get_opcodes() if p[0]!='equal']
            if not w or not v or len(parts)!=1:continue
            _,a,b,c,d=parts[0]
            require(w[:a]==v[:c] and w[b:]==v[d:],'context')
            partial='\n'.join(w[:a]+['[PATCH]']+w[b:])
            miss='\n'.join(w[a:b]) or '(insert no line)'
            gold='\n'.join(v[c:d]) or '(insert no line)'
            def ask(x,y):
                t=('Which patch makes the named Python algorithm correct? Respond with A or B only.\n'
                   +basename+'\n'+partial+'\nA:\n'+x+'\nB:\n'+y)
                require('<|' not in t,'control')
                return tok.encode(PREFACE+USER+t+END+MODEL).ids
            positive,negative=ask(gold,miss),ask(miss,gold)
            require(positive!=negative and max(len(positive),len(negative))<512,'repair length')
            out.append((basename,positive,negative))
    require(len(out)==40,str(len(out))+' repair roster')
    return sorted(out,key=lambda r:digest(('IW12/repair/'+r[0]).encode()))


def source(folder,tk):
    from tokenizers import Tokenizer
    tok=Tokenizer.from_str(load(tk,TK).decode())
    require([tok.encode(x).ids for x in ('A','B',END,'YES','NO')]==
            [[32],[33],[STOP],[146946],[145914]],'decision alphabet')
    base=Path(folder)
    data=solved(tok,load(base/'he.gz',HE))
    fix=repairs(tok,load(base/'qb.zip',QB))
    seen=data[:24]
    panel=fix[:20]
    items=dict(solutions=seen,repairs=panel)
    pins=dict(HE=HE,QB=QB,tokenizer=TK,eligible=len(data),
              screen={k:[(n,len(a),len(b),pin([a,b])) for n,a,b in rows] for k,rows in items.items()},
              fit=pin(data[24:56]),reserved_solution=pin(data[56:104]),reserved_repair=pin(fix[20:]),
              qualification=pin(items))
    return pins,items,tok


def paths(doc):
    # Infer every next body token plus the stop. The model never sees a reference future.
    result=[]
    for uid,seq,answer in doc['solutions']:
        result.append(('code',uid,seq+answer,[*range(len(seq)-1,len(seq)+len(answer))],answer+[STOP]))
    for uid,first,second in doc['repairs']:
        for k,q in enumerate((first,second)):
            result.append(('repair',uid+'-'+str(k),q,[len(q)-1],[32+k]))
    return result


def pack(rows,limit=820):
    batch=[];cost=0
    for row in rows:
        if cost+len(row[2])>limit:
            require(batch and cost<=limit,'context')
            yield batch
            batch=[];cost=0
        batch.append(row)
        cost+=len(row[2])
    require(batch and cost<=limit,'context')
    yield batch


if __name__=='__main__':
    a,b,_=source(sys.argv[1],sys.argv[2])
    print(json.dumps(a,indent=1,sort_keys=True))
