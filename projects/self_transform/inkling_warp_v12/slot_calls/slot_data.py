"""Read inert text from the pinned MASSIVE 1.1 archive. No remote code or eval."""
from __future__ import annotations
import re,hashlib,json,sys,tarfile,unicodedata
from pathlib import Path
from collections import Counter,defaultdict

ARCHIVE='4cba5faa11c71437928e17cb1b9b3d8b8e727e7ea363a3a9a8045e19c0491577'
ENGLISH='08519581ddef5807e591e871b0573a9f6a1494e1b2ecc147f77a544aaba991bc'
TK='b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'
NAMES="""calendar_set play_music weather_query calendar_query qa_factoid news_query email_sendemail
qa_definition datetime_query transport_query play_radio email_query calendar_remove cooking_recipe
play_audiobook alarm_set recommendation_locations takeaway_order email_querycontact qa_currency
recommendation_events play_podcasts qa_stock transport_ticket takeaway_query play_game
iot_hue_lightchange transport_taxi datetime_convert lists_createoradd lists_remove transport_traffic""".split()
SPLITS={'fit':8,'dev':4,'fresh':6}
ARG=re.compile(r'\[([a-z_]+) : ([^\[\]]+)\]')
STOP=200010
LIMIT=48
SYSTEM=('Parse this assistant request into one MASSIVE call. '
        'Use intent|slot=value|slot=value with the original English names. '
        'Copy each value exactly, in mention order. Return only the call.')
HEADER='<|message_system|><|content_text|>'+SYSTEM+'<|end_message|><|message_system|><|content_text|>Thinking effort level: 0<|end_message|>'
USER='<|message_user|><|content_text|>'
END='<|end_message|>'
MODEL='<|message_model|><|content_text|>'


def need(x,msg):
    if not x:raise ValueError(msg)


def digest(data):
    if isinstance(data,str):data=data.encode()
    return hashlib.sha256(data).hexdigest()


def rep(z):
    return json.dumps(z,separators=(',',':'),sort_keys=True,ensure_ascii=False)


def pin(z):return digest(rep(z))
def normalized(z):return ''.join(c for c in unicodedata.normalize('NFKC',z).lower() if c.isalnum())


def extract(file):
    need(digest(Path(file).read_bytes())==ARCHIVE,'pinned archive')
    data=[]
    with tarfile.open(file,'r:gz') as src:
        node=src.getmember('1.1/data/en-US.jsonl')
        need(node.isfile() and node.size<20000000,'source member')
        for line in src.extractfile(node):
            row=json.loads(line)
            if row['partition']=='train':
                data.append({k:row[k] for k in ('id','scenario','intent','utt','annot_utt')})
    need(len(data)==11514 and digest(json.dumps(data,sort_keys=True)+'\n')==ENGLISH,'English training digest')
    return data


def answer(action,terms):
    return action+''.join('|'+k+'='+v for k,v in terms)


def prompt(text):return HEADER+USER+text+END+MODEL


def parse(r):
    a=r['annot_utt']
    if r['intent'] not in NAMES:return
    x=r['utt']
    if len(x.split())>22 or re.search(r'[|=<>@\n\r]|\d{4}',x) or normalized(x)=='':return
    mo=list(ARG.finditer(a))
    if not 1<=len(mo)<=4 or ARG.sub(lambda m:m[2],a)!=x:return
    if any(m[1] in ('email_address','personal_info') for m in mo):return
    cursor=0
    tokens=[]
    tags=[]
    fields=[]
    for m in mo:
        prefix=a[cursor:m.start()]
        if prefix and not prefix.endswith(' '):return
        v=m[2]
        if v!=v.strip():return
        tokens+=prefix.split()+v.split()
        tags+=['O']*len(prefix.split())+['B-'+m[1]]+['I-'+m[1]]*(len(v.split())-1)
        fields.append([m[1],v])
        cursor=m.end()
        if cursor<len(a) and a[cursor]!=' ':return
    tokens+=a[cursor:].split()
    tags+=['O']*len(a[cursor:].split())
    if ' '.join(tokens)!=x:return
    need(len(tokens)==len(tags),'tagging')
    return dict(case=r['id'],action=r['intent'],scenario=r['scenario'],text=x,tags=tags,
                args=fields,target=answer(r['intent'],fields))


def sample(source,tok):
    need(len(set(NAMES))==32 and tok.encode(END).ids==[STOP],'source')
    counts=Counter(normalized(r['utt']) for r in source)
    groups=defaultdict(list)
    for r in source:
        if counts[normalized(r['utt'])]==1:
            x=parse(r)
            if x:groups[x['action']].append(x)
    grids={k:[] for k in SPLITS}
    chosen=set()
    for label in NAMES:
        pool=sorted(groups[label],key=lambda q:digest('ST12/generative/slot-v1/'+q['case']))
        cursor=0
        for split,size in SPLITS.items():
            n=0
            while n<size and cursor<len(pool):
                r=pool[cursor];cursor+=1
                if r['target'] in chosen:continue
                ids=tok.encode(prompt(r['text'])).ids
                goal=tok.encode(r['target']+END).ids
                if len(goal)>LIMIT or len(ids)+len(goal)>112:continue
                need(goal[-1]==STOP and STOP not in goal[:-1] and
                    tok.decode(goal[:-1],skip_special_tokens=False)==r['target'],'decode')
                grids[split].append(dict(**r,ids=ids,goal=goal))
                n+=1
                chosen.add(r['target'])
            need(n==size,'coverage '+label)
    for k,rows in grids.items():
        rows.sort(key=lambda q:digest('ST12/slots/order/'+q['case']))
        need(len(rows)==32*SPLITS[k],'count')
    return grids


def feature_set(r):return {k for k,v in r['args']}
def spans(rows):return {w for x in rows for _,w in x['args']}


def publish(data):
    a,b,f=data['fit'],data['dev'],data['fresh']
    dev_only={'fit':a,'dev':b}
    inputs={'fit':a,'dev':[{k:r[k] for k in ('case','ids','text')} for r in b]}
    public={}
    for part,rows in dev_only.items():
        public[part]=[dict(case=r['case'],action=r['action'],scenario=r['scenario'],slots=[k for k,_ in r['args']],
                      source=digest(r['text']),answer=digest(r['target']),ids=pin(r['ids']),goal=pin(r['goal']),
                      prefix=len(r['ids']),length=len(r['goal'])) for r in rows]
    fields=set().union(*map(feature_set,a))
    ix=dict(archive=ARCHIVE,training=ENGLISH,tokenizer=TK,prompt=SYSTEM,cap=LIMIT,inputs=pin(inputs),
            fresh=dict(count=len(f),digest=pin(f)),cases=public,metadata=pin(dev_only),fields=sorted(fields),
            dev_unseen_types=sorted(set().union(*map(feature_set,b))-fields),
            dev_unseen_values=sum(bool(spans([row])-spans(a)) for row in b))
    return ix,inputs,dev_only


def load(file,layout):
    staged=json.loads(Path(file).read_bytes())
    ix=json.loads(Path(layout).read_bytes())
    need(sorted(staged)==['dev','fit'] and pin(staged)==ix['inputs'] and ix['tokenizer']==TK and ix['cap']==LIMIT,'staging')
    need(all(sorted(q)==['case','ids','text'] for q in staged['dev']),'withheld labels')
    return staged


if __name__=='__main__':
    from tokenizers import Tokenizer
    archive,tokenizer=sys.argv[1:3]
    need(digest(Path(tokenizer).read_bytes())==TK,'tokenizer')
    index,training,judge=publish(sample(extract(archive),Tokenizer.from_file(tokenizer)))
    if len(sys.argv)>3:
        folder=Path(sys.argv[3])
        (folder/'slot-inputs.json').write_text(rep(training)+'\n')
        (folder/'slot-judge.json').write_text(rep(judge)+'\n')
    print(json.dumps(index,sort_keys=True,indent=1))
