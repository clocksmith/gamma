"""Build a phoneme and a part-of-speech service from two pinned public files.

Do not emit any reserved text. Only a digest of the selected unused corpus is
written. Keep raw fitting data and development labels out of the repository.
"""
from __future__ import annotations
from collections import Counter,defaultdict
from pathlib import Path
import hashlib,re,json,sys

PIN={'cmudict.dict':'81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22',
     'en_ewt-ud-train.conllu':'fa6b2c9fc048273ee52f9609bcdc5880df366b6b72847e01a353259ea78c2a37'}
TK='b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'
SIZES={'fit':256,'dev':48,'reserve':64}
STOP=200010
LIMIT=48
END='<|end_message|>'
USER='<|message_user|><|content_text|>'
AGENT='<|message_model|><|content_text|>'
SYS='<|message_system|><|content_text|>'
CONTRACT={
 'phones':('Give the American English CMUdict pronunciation of this word. '
           'Use ARPAbet with stress digits on vowels. Separate phones with one space. '
           'Return just the sequence, no word or punctuation.'),
 'tags':('Assign a Universal Dependencies English UPOS tag to each space-separated token, including punctuation. '
         'Return just the tags in order, separated by one space. '
         'Use ADJ ADP ADV AUX CCONJ DET INTJ NOUN NUM PART PRON PROPN PUNCT SCONJ SYM VERB X.')}
UPOS=set('ADJ ADP ADV AUX CCONJ DET INTJ NOUN NUM PART PRON PROPN PUNCT SCONJ SYM VERB X'.split())
VOWELS='AA AE AH AO AW AY EH ER EY IH IY OW OY UH UW'.split()
PHONES=set('B CH D DH F G HH JH K L M N NG P R S SH T TH V W Y Z ZH'.split())|{
            v+str(k) for v in VOWELS for k in range(3)}


def need(ok,why):
    if not ok:raise ValueError(why)


def sha(b):
    return hashlib.sha256(b.encode() if isinstance(b,str) else b).hexdigest()


def canonical(row):
    return json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(',',':'))


def pin(q):return sha(canonical(q))


def header(task):
    return SYS+CONTRACT[task]+END+SYS+'Thinking effort level: 0'+END


def prompt(task,text,shots=()):
    return header(task)+''.join(USER+q['text']+END+AGENT+q['target']+END for q in shots)+USER+text+END+AGENT


def treebank(ewt):
    tokens=Counter()
    eligible={}
    already=set()
    document=None
    for block in ewt.strip().split('\n\n'):
        lines=block.splitlines()
        ids=[s.split(' = ',1)[1] for s in lines if s.startswith('# newdoc id = ')]
        need(len(ids)<=1,'document')
        if ids:document=ids[0]
        need(document is not None,'first document')
        words=[s.split('\t') for s in lines if s and s[0]!='#']
        for e in words:
            if e[0].isdigit():tokens[e[1].casefold()]+=1
        if not 5<=len(words)<=10:continue
        if any(not e[0].isdigit() or e[3]=='PROPN' or
               re.fullmatch(r'[A-Za-z]+|[.,?!;:]',e[1]) is None for e in words):continue
        pos=[w[3] for w in words]
        need(set(pos)<=UPOS,'label set')
        if not set(pos)&{'NOUN','PRON','ADJ'} or not set(pos)&{'VERB','AUX'}:continue
        text=' '.join(w[1] for w in words)
        if text.casefold() in already:continue
        already.add(text.casefold())
        key=sha('IW12/TAGDOC/'+document)
        bucket=int(key,16)%100
        name='fit' if bucket<70 else 'dev' if bucket<85 else 'reserve'
        trial=sha('IW12/POS/item/'+text.casefold())
        eligible[trial]=dict(case=trial,text=text,target=' '.join(pos),group=key,pool=name)
    return tokens,eligible


def pronunciations(file,freq):
    table=defaultdict(set)
    for line in file.splitlines():
        pieces=line.partition('#')[0].strip().split()
        if len(pieces)<2:continue
        w=re.sub(r'\(\d+\)$','',pieces[0].lower())
        if not re.fullmatch('[a-z]{4,10}',w) or freq[w]<3:continue
        table[w].add(tuple(pieces[1:]))
    output={}
    for word,candidates in table.items():
        if len(candidates)!=1:continue
        sounds,=candidates
        if not 3<=len(sounds)<=9 or not any(x.endswith('1') for x in sounds):continue
        need(set(sounds)<=PHONES,'phone inventory')
        trial=sha('IW12/PRON/item/'+word)
        output[trial]=dict(case=trial,text=word,target=' '.join(sounds),group=trial,pool=None)
    return output


def draw(task,values,tok):
    picked=set()
    groups={}
    out={}
    for name,n in SIZES.items():
        rows=[]
        for key in sorted(values):
            r=values[key]
            if key in picked or r['pool'] not in (None,name):continue
            if r['group'] in groups and (groups[r['group']][0]!=name or groups[r['group']][1]>=2):continue
            ids=tok.encode(prompt(task,r['text'])).ids
            goal=tok.encode(r['target']+END).ids
            need(goal[-1]==STOP and goal.count(STOP)==1 and ids.count(STOP)==3,'framing')
            need(tok.decode(goal[:-1],skip_special_tokens=False)==r['target'],'target boundary')
            need(len(goal)<=LIMIT and len(ids)+len(goal)<=256,'task horizon')
            rows.append(dict(case=key,text=r['text'],ids=ids,group=r['group'],target=r['target'],goal=goal))
            picked.add(key)
            groups.setdefault(r['group'],[name,0])[1]+=1
            if len(rows)==n:break
        need(len(rows)==n,'coverage '+task+' '+name)
        out[name]=rows
    return out


def release(task,parts):
    visible={s:parts[s] for s in ('fit','dev')}
    inputs={'fit':parts['fit'],'dev':[{k:v[k] for k in ('case','ids','text')} for v in parts['dev']]}
    audit={}
    for split,rows in visible.items():
        audit[split]=[dict(case=r['case'],group=r['group'],target=sha(r['target']),
                 ids=pin(r['ids']),goal=pin(r['goal']),n=len(r['goal']),prefix=len(r['ids'])) for r in rows]
    return dict(task=task,prompt=CONTRACT[task],sources=PIN,tokenizer=TK,capacity=LIMIT,
                inputs=pin(inputs),audit=pin(visible),fit=pin(inputs['fit']),visible=audit,
                reserved=dict(count=len(parts['reserve']),commitment=pin(parts['reserve']))),inputs,visible


def write(p,x):
    with p.open('x',encoding='utf-8') as f:f.write(canonical(x)+'\n')


def make(folder,tokenizer,out):
    from tokenizers import Tokenizer
    for name,v in PIN.items():need(sha((folder/name).read_bytes())==v,'source')
    need(sha(tokenizer.read_bytes())==TK,'tokenizer')
    tok=Tokenizer.from_file(str(tokenizer))
    words,tags=treebank((folder/'en_ewt-ud-train.conllu').read_text())
    phones=pronunciations((folder/'cmudict.dict').read_text(),words)
    out.mkdir()
    for task,data in [('phones',phones),('tags',tags)]:
        result=draw(task,data,tok)
        report,inputs,gold=release(task,result)
        write(out/(task+'-inputs.json'),inputs)
        write(out/(task+'-judge.json'),gold)
        write(out/(task+'-index.json'),report)
        print(task,{k:len(rows) for k,rows in result.items()},'fitting tokens',sum(len(r['goal']) for r in inputs['fit']),
              'reserve',report['reserved']['commitment'])


if __name__=='__main__':
    need(len(sys.argv)==4,'build_jobs.py sources tokenizer output')
    make(*map(Path,sys.argv[1:]))
