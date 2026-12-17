"""After-the-fact failure audit. Never substitutes for grading native replies."""
import json
import sys
import re
import runpy
from types import SimpleNamespace
from unittest.mock import patch
from verify import GRAMMAR, checked
from verify import HERE, check, referee
import plain


def with_header(query,text):
    # The application knows the requested signature, never the correct expression.
    # Do not replace an existing name, reorder terms or insert operators.
    name=plain._name(plain._clean(query))
    if not name:return None
    s=text.strip()
    if s.startswith(('if ', 'if(', 'return ', 'let ')):
        return 'fn '+name+'(a, b) { '+s+' }'
    return None


# Reuse the bounded Python/Scheme parser. Keep the historical dataset reader
# outside the process. Translate only complete statements with no calls.
parser=GRAMMAR/'translate.py'
checked(parser,'548a36fd4440b44c2ba13d58cf57fd759d5a0e5438b668d246205feba5a7a56a')
with patch.dict(sys.modules,read_cases=SimpleNamespace(pin=None)):
    translate=runpy.run_path(str(parser))['translate']


def alternate(query,text):
    name=plain._name(plain._clean(query))
    if not name:return None
    s=text.strip()
    if not s.isascii() or len(s)>4000:return None
    if s.startswith(name+'(a, b):'):s='def '+s
    if s.startswith(('def ','(')):
        try:return translate(s)[1]
        except (ValueError,SyntaxError,RecursionError,TypeError,OverflowError):return None
    declaration=r'function\s+'+re.escape(name)+r'\s*\(\s*a\s*,\s*b\s*\)\s*\{([^{}]+)\}'
    wrapped=re.fullmatch(declaration,s)
    if wrapped:s=wrapped.group(1).strip()
    # Both operands are integers. Admit only a comparison and two return
    # expressions in the original order. The same restricted grammar grades them.
    cond=r'([ab]\s*(?:!==|===|!=|==|<=|>=|<|>)\s*[ab])'
    expr=r'([ab0-9\s()+*-]+)'
    m=re.fullmatch(r'if\s*\(\s*'+cond+r'\s*\)\s*return\s+'+expr+r';\s*return\s+'+expr+r';',s)
    if not m:m=re.fullmatch(r'return\s+'+cond+r'\s*\?\s*'+expr+r':\s*'+expr+r';',s)
    if not m:return None
    c,x,y=m.groups()
    c=c.replace('!==','!=').replace('===','==')
    return f'fn {name}(a, b) {{ if ({c}) {{ return {x}; }} return {y}; }}'


def audit():
    cases={r['id']:r for r in check()}
    result={}
    for row in json.loads((HERE/'answers.json').read_bytes()):
        out=result.setdefault(row['mode'],dict(native=[],wrong_value=[],missing_header=[],other_dialect=[],other_form=[],unfinished=[]))
        k=row['id']
        if not row['ended']:label='unfinished'
        elif row['code']:label='native'
        elif row['syntax']:label='wrong_value'
        else:
            wrapped=with_header(cases[k]['code'],row['text'])
            good=wrapped and referee.grade(k,row['action'],wrapped,True)['code']
            if good:label='missing_header'
            else:
                converted=alternate(cases[k]['code'],row['text'])
                ok=converted and referee.grade(k,row['action'],converted,True)['code']
                label='other_dialect' if ok else 'other_form'
        out[label].append(k)
    assert all(sum(map(len,v.values()))==8 for v in result.values())
    return result


if __name__=='__main__':
    result=audit()
    text=json.dumps(result,indent=2,sort_keys=True)+'\n'
    path=HERE/'shape.json'
    if sys.argv[1:]==['write']:path.write_text(text)
    else:assert path.read_text()==text
    for name,d in result.items():print(name,*(len(i) for i in d.values()))
