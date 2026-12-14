"""Independent small-language semantics. No calls, arbitrary statements or Python source."""
import json,re,operator as op
from itertools import product
from hashlib import sha256

CMP={'<':op.lt,'<=':op.le,'>':op.gt,'>=':op.ge,'==':op.eq,'!=':op.ne}
MATH={'+':op.add,'-':op.sub,'*':op.mul}
GRID=list(product(range(-5,13),repeat=2))
TOK=re.compile(r'[a-zA-Z_][a-zA-Z_0-9]*|[0-9]{1,8}|[<>!=]=|[(){}:;,+*=<>-]')
FENCE=re.compile(r'\x60{3}[a-zA-Z0-9_+-]*[ \t]*\r?\n(.*?)\r?\n\x60{3}',re.S)
RESERVED={'fn','let','if','else','return','true','false','null','const','while','for','break','continue',
          'async','await','match','loop','switch','try','catch','throw','i32','i64','string','bool','f32','f64'}


def target(k,a,b):
    # Written independently of the decoder. Comparisons include the equality branch.
    return dict(parcel=a+2 if a<b else b-1,freight=2*a if a==b else a+b+1,
          knot=abs(a-b),stair=b+3 if a<=b else a-2,pocket=a+b if a>=b else b-4,
          chalk=a*b if a!=b else a+1,counter=0 if a==b else a-b+2,
          plank=3*b if a<b else a-3,latch=2*a+b if a>b else a+2,
          crane=a+b if a!=b else a-6,glade=a*b if a>=b else 2*b,
          stone=a-1 if a<=b else b+4,drawer=b+1 if a>b else b-1,
          hinge=b-a if a<b else a+b,berry=a+5 if a==b else b-2,
          spool=a-2 if a!=b else 2*b+1)[k]


def check(test):
    if not test:raise ValueError('outside grammar')


class Grammar:
    def __init__(self,s):
        check(len(s)<4000 and all(c not in s for c in ('--','++','/*','//')))
        self.x=[]
        i=0
        while i<len(s):
            if s[i] in ' \t\n\r':
                i+=1
                continue
            match=TOK.match(s,i)
            check(match and len(self.x)<200)
            self.x.append(match.group())
            i=match.end()
        self.i=0
        self.names={'a','b'}

    def see(self):
        return self.x[self.i] if self.i<len(self.x) else ''

    def take(self,required=None):
        v=self.see()
        check(v and (required is None or v==required))
        self.i+=1
        return v

    def annotation(self):
        if self.see()==':':
            self.take()
            check(self.take() in ('i32','i64'))

    def program(self,k):
        self.take('fn')
        self.take(k)
        self.take('(')
        self.take('a')
        self.annotation()
        self.take(',')
        self.take('b')
        self.annotation()
        self.take(')')
        self.annotation()
        v=self.block()
        check(not self.see())
        return v

    def atom(self):
        v=self.take()
        if v=='(':
            a=self.expr()
            self.take(')')
            return a
        if v=='-':return ('-',0,self.atom())
        if v.isdigit():
            check(str(int(v))==v)
            return int(v)
        check(v in self.names)
        return v

    def term(self):
        a=self.atom()
        while self.see()=='*':a=(self.take(),a,self.atom())
        return a

    def expr(self):
        a=self.term()
        while self.see() in ('+','-'):a=(self.take(),a,self.term())
        return a

    def block(self):
        self.take('{')
        old=set(self.names)
        body=[]
        while self.see()!='}':
            start=self.take()
            if start=='let':
                name=self.take()
                check(name not in RESERVED|self.names and re.fullmatch('[a-zA-Z_][a-zA-Z0-9_]*',name))
                self.annotation()
                self.take('=')
                body.append(('let',name,self.expr()))
                self.take(';')
                self.names.add(name)
            elif start=='if':
                self.take('(')
                left=self.expr()
                sign=self.take()
                check(sign in CMP)
                right=self.expr()
                self.take(')')
                yes=self.block()
                no=[]
                if self.see()=='else':
                    self.take()
                    no=self.block()
                body.append(('if',left,sign,right,yes,no))
            else:
                check(start=='return')
                body.append(('return',self.expr()))
                self.take(';')
        self.take('}')
        self.names=old
        return body


def value(q,ctx):
    if isinstance(q,int):return q
    if isinstance(q,str):return ctx[q]
    sign,a,b=q
    result=MATH[sign](value(a,ctx),value(b,ctx))
    check(-2**31<=result<2**31)
    return result


def result(block,args):
    ctx=dict(args)
    for st in block:
        if st[0]=='return':return value(st[1],ctx)
        if st[0]=='let':
            ctx[st[1]]=value(st[2],ctx)
        else:
            _,x,test,y,left,right=st
            flag=CMP[test](value(x,ctx),value(y,ctx))
            v=result(left if flag else right,ctx)
            if v is not None:return v
    return None


def hem(k,s):
    out=dict(grammar=False,grid=0,exact=False)
    try:
        ast=Grammar(s).program(k)
        out.update(grammar=True,tree=ast)
        out['grid']=sum(result(ast,dict(a=a,b=b))==target(k,a,b) for a,b in GRID)
        out['exact']=out['grid']==len(GRID)
    except (ValueError,RecursionError):pass
    return out


def parsed(s):
    def unique(pairs):
        check(len(dict(pairs))==len(pairs))
        return dict(pairs)
    def invalid(x):raise ValueError(x)
    return json.loads(s,object_pairs_hook=unique,parse_constant=invalid)


def same(x,y):
    if type(x)!=type(y):return False
    if isinstance(x,dict):return x.keys()==y.keys() and all(same(x[k],y[k]) for k in x)
    if isinstance(x,list):return len(x)==len(y) and all(same(a,b) for a,b in zip(x,y))
    return x==y


def typed(oracle,s):
    keys=oracle['edits'][0]
    out=dict(grammar=False,exact=False,body=False,fields={key:False for key in keys})
    try:
        x=parsed(s)
        out['grammar']=True
        out['exact']=same(oracle,x)
        if isinstance(x,dict) and isinstance(x.get('edits'),list):x=x['edits']
        if isinstance(x,list) and len(x)==1:x=x[0]
        if isinstance(x,dict):
            out['body']=same(keys,x)
            out['fields']={k:k in x and same(x[k],v) for k,v in keys.items()}
    except (ValueError,RecursionError):pass
    return out


def grade(key,s,ended,gold=None):
    run=(lambda x:typed(gold,x)) if gold is not None else (lambda x:hem(key,x))
    raw=run(s)
    m=FENCE.fullmatch(s.strip())
    adjusted=run(m[1]) if m else raw
    return dict(sha_text=sha256(s.encode()).hexdigest(),raw=raw,ended=ended,fence=m is not None,
                adjusted=adjusted,pass_raw=ended and raw['exact'],
                pass_normalized=ended and adjusted.get('body',adjusted['exact']))
