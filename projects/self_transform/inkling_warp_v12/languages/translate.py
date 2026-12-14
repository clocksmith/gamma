"""Fixed bounded translation. Accept inert syntax trees and emit canonical mathematical expressions."""
import ast,re
from semantics import check,FENCE,hem,CMP,MATH
from read_cases import pin

OPS={ast.Lt:'<',ast.LtE:'<=',ast.Gt:'>',ast.GtE:'>=',ast.Eq:'==',ast.NotEq:'!=',
     ast.Add:'+',ast.Sub:'-',ast.Mult:'*'}


def arithmetic(e):
    if type(e)==ast.Name:
        check(e.id in ('a','b'))
        return e.id
    if type(e)==ast.Constant:
        check(type(e.value)==int and 0<=e.value<10**8)
        return str(e.value)
    if type(e)==ast.UnaryOp and type(e.op)==ast.USub:return '(-'+arithmetic(e.operand)+')'
    check(type(e)==ast.BinOp and OPS.get(type(e.op)) in MATH)
    return '('+arithmetic(e.left)+' '+OPS[type(e.op)]+' '+arithmetic(e.right)+')'


def branch(test,left,right):
    check(type(test)==ast.Compare and len(test.ops)==len(test.comparators)==1)
    comp=OPS.get(type(test.ops[0]))
    check(comp in CMP)
    cond=arithmetic(test.left)+' '+comp+' '+arithmetic(test.comparators[0])
    return 'if ('+cond+') { '+left+' }'+(' else { '+right+' }' if right else '')


def py_block(body):
    s=[]
    for v in body:
        if type(v)==ast.If:
            s.append(branch(v.test,py_block(v.body),py_block(v.orelse)))
        else:
            check(type(v)==ast.Return)
            x=v.value
            if type(x)==ast.IfExp:
                s.append(branch(x.test,'return '+arithmetic(x.body)+';','return '+arithmetic(x.orelse)+';'))
            else:s.append('return '+arithmetic(x)+';')
    return ' '.join(s)


def python_style(src):
    # Inspect only the syntax tree. No Python call node or attribute access is admissible.
    root=ast.parse(src,mode='exec')
    check(len(root.body)==1)
    fn=root.body[0]
    check(type(fn)==ast.FunctionDef and not fn.decorator_list and not getattr(fn,'type_params',()))
    a=fn.args
    check(not(a.vararg or a.kwarg or a.posonlyargs or a.kwonlyargs or a.defaults))
    check([v.arg for v in a.args]==['a','b'])
    for tag in [fn.returns]+[v.annotation for v in a.args]:
        check(tag is None or (type(tag)==ast.Name and tag.id=='int'))
    return fn.name,py_block(fn.body)


def s_expr(s):
    tokens=re.findall(r'[()]|[^\s()]+',s)
    check(len(tokens)<220)
    level=[[]]
    for tok in tokens:
        if tok=='(':
            check(len(level)<40)
            level.append([])
        elif tok==')':
            check(len(level)>1)
            xs=level.pop()
            level[-1].append(xs)
        else:level[-1].append(tok)
    check(len(level)==len(level[0])==1)
    return level[0][0]


def basic(z):
    if isinstance(z,str):
        check(z in ('a','b') or re.fullmatch('-?(0|[1-9][0-9]{0,7})',z))
        return z
    check(isinstance(z,list) and len(z)>=2 and isinstance(z[0],str) and z[0] in MATH)
    if len(z)==2 and z[0]=='-':return '(-'+basic(z[1])+')'
    check(len(z)>=3)
    return '('+(' '+z[0]+' ').join(basic(x) for x in z[1:])+')'


def predicate(x):
    check(isinstance(x,list) and len(x) in (2,3))
    if x[0]=='not':
        check(len(x)==2)
        a,sign,b=predicate(x[1])
        return a,{'<':'>=','>':'<=','==':'!=','!=':'==','<=':'>','>=':'<'}[sign],b
    check(len(x)==3 and x[0] in ('<','>','>=','<=','='))
    return basic(x[1]),'==' if x[0]=='=' else x[0],basic(x[2])


def scheme_style(src):
    u=s_expr(src)
    check(isinstance(u,list) and len(u)==3 and u[0]=='define')
    check(isinstance(u[1],list) and len(u[1])==3 and u[1][1:]==['a','b'] and isinstance(u[1][0],str))
    f=u[2]
    check(isinstance(f,list) and len(f)==4 and f[0]=='if')
    cond=' '.join(predicate(f[1]))
    body='if ('+cond+') { return '+basic(f[2])+'; } else { return '+basic(f[3])+'; }'
    return u[1][0],body


def translate(txt):
    src=txt.strip()
    check(len(src)<=4000 and src.isascii())
    match=FENCE.fullmatch(src)
    if match:src=match[1].strip()
    if src.startswith('fn '):return 'native',src
    if src.startswith('def '):label,(name,block)='python',python_style(src)
    else:label,(name,block)='scheme',scheme_style(src)
    check(re.fullmatch('[a-zA-Z_][a-zA-Z_0-9]*',name))
    return label,'fn '+name+'(a: i32, b: i32): i32 { '+block+' }'


def measure(key,src,ended):
    try:
        label,replacement=translate(src)
        z=hem(key,replacement)
        return dict(source=label,pass_semantic=ended and z['exact'],tree=z.get('tree'),grid=z['grid'])
    except (ValueError,SyntaxError,RecursionError,TypeError,OverflowError):
        return dict(source='other',pass_semantic=False)


if __name__=='__main__':
    import sys,collections,json
    from pathlib import Path
    from tokenizers import Tokenizer
    from corpus import STOP
    mode,folder,model=sys.argv[1:]
    check(mode in ('--score','--progress'))
    tok=Tokenizer.from_file(model)
    for arm in ('base','hemlang'):
        data={}
        for part in (0,8):
            p=Path(folder)/(arm+'-hemlang-'+str(part))
            if mode=='--progress' and not p.with_suffix('.json').exists():continue
            meta=json.loads(p.with_suffix('.json').read_bytes())['items']
            for k,ids in json.loads(p.with_suffix('.private').read_bytes()).items():
                check(pin(ids)==meta[k]['sha'])
                ended=ids[-1]==STOP
                src=tok.decode(ids[:-1] if ended else ids,skip_special_tokens=False)
                data[k]=measure(k,src,ended)
        if mode=='--score':
            check(len(data)==16)
            path=Path(folder)/(arm+'-translated.json')
            raw=json.dumps(data,sort_keys=True,indent=1)+'\n'
            if path.exists():check(path.read_text()==raw)
            else:path.write_text(raw)
        print(arm,len(data),sum(x['pass_semantic'] for x in data.values()),
              collections.Counter(x['source'] for x in data.values()))
