"""Deterministic, prefix-only grammar shared by all generators. No dev answers."""
from desks import DESKS
from mask import check

USER,TXT,END,MODEL=200000,200004,200010,200001
BAR,EQ=91,28
MAX=48
NAMES=' '.join(DESKS.values()).split()


class Language:
    def __init__(self,tok,tasks):
        self.tok=tok
        self.actions={d:[(self.tokens(a),NAMES.index(a)) for a in DESKS[d].split()] for d in DESKS}
        roles=set()
        for data in tasks.values():
            for r in data['fit']:
                target=self.text(r['goal'][:-1])
                roles.update(z.split('=')[0] for z in target.split('|')[1:])
        self.schema=('\n'.join(DESKS.values())+'\n'+' '.join(sorted(roles))).encode('ascii')
        self.labels=[self.tokens(x) for x in sorted(roles)]
        self.minimum=min(map(len,self.labels))
        check(len(roles)==38 and self.tokens('|=') and self.tokens('|')==(BAR,) and
              self.tokens('=')==(EQ,) and len(NAMES)==32,'catalog')

    def tokens(self,x):
        return tuple(self.tok.encode(x,add_special_tokens=False).ids)

    def text(self,ids):
        return self.tok.decode(ids,skip_special_tokens=False)

    def start(self,d,seq):
        k=len(seq)-1-seq[::-1].index(USER)
        check(seq[k+1]==TXT and seq[-3:]==[END,MODEL,TXT],'message')
        words=self.text(seq[k+2:-3]).split()
        return Grammar(self,d,words)


class Grammar:
    # If a phrase occurs repeatedly, its earliest possible end admits all
    # continuations admitted by a later end. Keep that index, not a guess.
    def __init__(self,language,d,words):
        self.lang=language
        self.d=d
        self.phase=self.n=self.fields=self.cursor=0
        self.operation=None
        self.part=()
        self.terms=[]
        for i in range(len(words)):
            for j in range(i+1,len(words)+1):
                tokens=language.tokens(' '.join(words[i:j]))
                check(tokens and not set(tokens)&{BAR,EQ,END},'span')
                self.terms.append((i,j,tokens))
        check(self.terms,'empty user text')
        self.best=[min(len(w) for i,j,w in self.terms if i>=k) for k in range(len(words))]
        self.best.append(MAX+1)

    def gates(self):
        # The two extra terms see only the domain, stage and completed operation.
        if not self.phase:return 1,4+list(DESKS).index(self.d)
        return 1+self.phase,10+self.operation*2+self.phase-1

    def allowed(self):
        choices=set()
        size=len(self.part)
        left=MAX-self.n
        def accept(seq,mark,after):
            if seq[:size]==self.part and len(seq)-size+1+after<=left:
                choices.add(seq[size] if len(seq)>size else mark)
        name_cost=self.lang.minimum+1
        if self.phase==0:
            for a,_ in self.lang.actions[self.d]:
                accept(a,BAR,name_cost+self.best[0]+1)
        elif self.phase==1:
            for label in self.lang.labels:
                accept(label,EQ,self.best[self.cursor]+1)
        else:
            for i,j,tokens in self.terms:
                if i>=self.cursor:
                    accept(tokens,END,0)
                    if self.fields<4:accept(tokens,BAR,name_cost+self.best[j]+1)
        check(choices,'no legal continuation')
        return sorted(choices)

    def feed(self,x):
        check(x in self.allowed(),'illegal token')
        self.n+=1
        if x==END:
            check(self.phase==2 and self.part,'end')
            self.phase=-1
        elif x==BAR:
            if self.phase==0:
                self.operation=next(i for name,i in self.lang.actions[self.d] if name==self.part)
            else:
                check(self.phase==2,'bar')
                self.cursor=min(j for i,j,seq in self.terms if i>=self.cursor and seq==self.part)
            self.part=()
            self.fields+=1
            self.phase=1
        elif x==EQ:
            check(self.phase==1,'equals')
            self.part=()
            self.phase=2
        else:
            self.part+=(x,)


def trace(language,d,item):
    p=language.start(d,item['ids'])
    data=[]
    for x in item['goal']:
        # A delimiter following a copied value does not get a value-token weight.
        data.append((p.gates(),p.allowed(),p.phase==2 and x not in (END,BAR)))
        p.feed(x)
    check(p.phase==-1,'complete')
    return data
