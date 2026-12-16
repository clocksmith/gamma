"""Two orders for the same set of fields after prediction of the operation."""
import json
from pathlib import Path
import sys
from time import perf_counter
import zlib
from desks import SYS,USER,MODEL,END as CLOSE,TAIL,DESKS,key
from call_language import Language,Grammar,BAR,EQ,END,MAX
from call_head import decoder
from mask import runtime,emit,Resident,attach,sha,check
from desk_serve import load,predict,INPUTS
from smallfit import ceiling

ORDERS=('name','phrase')


def request(lang,row):
    seq=row['ids']
    p=len(seq)-1-seq[::-1].index(200000)
    check(seq[p+1]==200004 and seq[-3:]==[END,200001,200004],'turn')
    return lang.text(seq[p+2:-3])


def book(lang,tasks):
    """Include support text and arguments. Reconstruct ordering without IDs."""
    data={n:[] for line in DESKS.values() for n in line.split()}
    for group in tasks.values():
        for r in group['fit']+group['val']['catalog']:
            act,*tail=lang.text(r['goal'][:-1]).split('|')
            data[act].append([request(lang,r),[q.split('=',1) for q in tail]])
    ordered=[[a,sorted(v)] for a,v in sorted(data.items())]
    check(len(data)==32 and all(len(v)==8 for a,v in ordered),'support')
    stream=json.dumps(ordered,separators=(',',':')).encode()
    return zlib.compress(stream,9)


def expression(args,order):
    return '|'.join('='.join(f if order=='name' else f[::-1]) for f in args)


def parse(text,order):
    pairs=[q.split('=',1) for q in text.split('|')]
    return pairs if order=='name' else [pair[::-1] for pair in pairs]


class Fields(Grammar):
    """Phase 1 reads labels and phase 2 copies words, in either order."""
    def __init__(self,lang,d,words):
        super().__init__(lang,d,words)
        self.first=1 if lang.order=='name' else 2
        self.phase=self.first
        self.fields=1

    def gates(self):
        return (self.phase,0)  # No learned parameters.

    def allowed(self):
        choices=set()
        n=len(self.part)
        remaining=MAX-self.n
        def offer(seq,end,need):
            if seq[:n]==self.part and len(seq)-n+1+need<=remaining:
                choices.add(seq[n] if len(seq)>n else end)
        for seq,pos in ([(x,self.cursor)for x in self.lang.labels] if self.phase==1 else
                        [(x,j)for i,j,x in self.terms if i>=self.cursor]):
            value=self.best[pos]
            label=self.lang.minimum
            if self.phase==self.first:
                offer(seq,EQ,1+(value if self.phase==1 else label))
            else:
                offer(seq,END,0)
                if self.fields<4:offer(seq,BAR,value+label+2)
        check(choices,'no continuation')
        return sorted(choices)

    def feed(self,x):
        check(x in self.allowed(),'field token')
        self.n+=1
        if x not in (END,BAR,EQ):
            self.part+=(x,)
            return
        if self.phase==2:
            self.cursor=min(j for i,j,seq in self.terms if i>=self.cursor and seq==self.part)
        self.part=()
        self.phase=-1 if x==END else 3-self.phase
        self.fields+=x==BAR


class Order(Language):
    def start(self,d,seq):
        return Fields(self,d,request(self,{'ids':seq}).split())


def prompt(lang,action,examples,text):
    tag='slot=value' if lang.order=='name' else 'value=slot'
    head=(SYS+'Extract the ordered MASSIVE fields for '+action+'. Return only '+tag+'|'+tag+
          ' using the original English slot names. Copy the exact values in mention order. '
          'Keep repeated fields. Use as many fields as needed. Examples follow.'+TAIL)
    def ask(q):return USER+q+CLOSE+MODEL
    full=head+''.join(ask(q)+expression(args,lang.order)+CLOSE for q,args in examples)
    ids=list(lang.tokens(full+ask(text)))
    check(len(ids)<=512 and request(lang,dict(ids=ids))==text,'length or encoding')
    return ids


def compose(lang,tasks,d,library,source):
    cases=tasks[d]['dev']['catalog']
    raw=json.loads(source)
    check(set(raw)=={q['case'] for q in cases},'actions')
    actions={}
    prompts=[]
    for row in cases:
        k=row['case']
        seq=raw[k]
        check(seq[-1]==END and BAR in seq,'complete parent')
        name=lang.text(seq[:seq.index(BAR)])
        check(name in DESKS[d].split(),'action')
        prompts.append(dict(case=k,ids=prompt(lang,name,library[name],request(lang,row))))
        actions[k]=name
    return prompts,actions


def run(source,first,out):
    runtime('st15_field_order','desks.json:open-support,dev-inputs,usual-near')
    begin=perf_counter()
    tasks=load(source)
    run=Resident(attach())
    lang=Order(run.tok,tasks)
    b=book(lang,tasks)
    examples=dict(json.loads(zlib.decompress(b)))
    emit(event='library',size=len(b),digest=sha(b),schema=sha(lang.schema),inputs=INPUTS,
         raw=len(zlib.decompress(b)),text_bytes=len(lang.schema),zlib=zlib.ZLIB_RUNTIME_VERSION)
    check(len(b)+len(lang.schema)+32<=16384,'size')
    for j,d in enumerate(DESKS):
        incoming=(first/(d+'_near.private')).read_bytes()
        for i in range(2):
            rule=lang.order=ORDERS[(i+j)%2]
            arm=d+'_'+rule
            items,actions=compose(lang,tasks,d,examples,incoming)
            emit(event='condition',arm=arm,parent=sha(incoming),choices=key(actions))
            with decoder(run,lang,d,None):
                emit(event='active',arm=arm,**run.facts())
                predict(run,items,arm,out)
            run.verify(arm,full=i==1)
            check(perf_counter()-begin<110*60,'time')
    emit(event='complete',seconds=perf_counter()-begin,peak_kib=ceiling())


if __name__=='__main__':
    run(*[Path(f).resolve() for f in sys.argv[1:]])
