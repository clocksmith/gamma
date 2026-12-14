"""Integer receipt audit and tabulation. Generation or setup timing is never a result here."""
from __future__ import annotations
import json,math,sys
from pathlib import Path

FAMILIES=('teacher','rank4')
AXES=('sibling','cross','split','adjacent')
SITES=(11,17,23)
N=2304*3072


def check(ok,reason):
    if not ok:raise ValueError(reason)


def record(row):
    bands=row['bands']
    check(len(bands)==192,'bands')
    n=sum(a[0] for a in bands)
    for j,q in enumerate(bands):
        e,L,l,t,p,s,m,h,r,d=q
        check(all(type(x)==int for x in q),'integer')
        check(all(-128<=a<=127 for a in (t,p,s)),'coefficients')
        i=j%24
        mult=(128*(i+1)+23)//24-(128*i+23)//24
        check(min(m,h)>=0 and m+h==2304*mult,'incidence')
        check(60*e>=L>=l>=0 and (l==L)==(t==p==s==0),'nesting')
        check(0<=r<=256**2 and 0<=d<=r*256,'search counts')
    grid=row['grid']
    fixed=grid-n
    check(fixed>0 and grid>fixed,'energy')
    K=60*fixed+sum(a[2] for a in bands)
    J=60*fixed+sum(a[1] for a in bands)
    check(0<=K<=J<=60*grid,'squared cost')
    noise=math.sqrt(N)/2
    check(0<=row['rounding']<=noise**2+1 and abs(math.sqrt(row['energy'])-math.sqrt(grid))<=noise,'rounding')
    limit=1-(max(0,math.sqrt(K/60)-noise)/(math.sqrt(grid)+noise))**2
    return dict(name=row['source'],layer=row['key'],layout=row['layout'],coverage=n/grid,
             shift=1-J/(60*grid),full=1-K/(60*grid),extra_pp=(J-K)*100/(60*grid),
             changed=sum(v[2]<v[1] for v in bands),upper=limit,grid=grid,l60=K,lone60=J,**row['options'])


def verify(rows):
    out=[]
    for q,tup in zip(rows,((a,k,b) for a in FAMILIES for k in SITES for b in AXES),strict=True):
        check((q['source'],q['key'],q['layout'])==tup,'order')
        out.append(record(q))
    for start in range(0,24,4):
        for q in rows[start:start+4]:
            for k in ('bytes_sha','options','grid','energy','rounding','ties_checked'):
                check(q[k]==rows[start][k],'different target')
    return out


def tables(out):
    print('# Oracle fits of the three output projections\n')
    print('Entries are percentages of squared target change explained, relative to leaving the matrix unchanged. '
          'The first quantities use nearest-grid targets. The conservative ceiling and the factor fits use the floating target. '
          'The last digit of each printed value is rounded. The reference sum of squares and the exact losses multiplied by 60 are in the JSON summary.\n')
    print('| Target | Layer | Layout | Addressable | Free shifts | With turns and waves | Extra points | Improved bands /192 | Float ceiling | Two-bit factor fit | Rank one | Rank four |')
    print('|:--|--:|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|')
    for q in out:
        pct=lambda k:format(100*q[k],'.4f')
        print('| '+' | '.join([q['name'],str(q['layer']),q['layout'],pct('coverage'),pct('shift'),pct('full'),
                               format(q['extra_pp'],'.7f'),str(q['changed']),pct('upper'),pct('q2'),pct('rank1'),pct('rank4')])+' |')
    print('\nEach row gives the paired family independent real translations in both coordinates for every row and band. '
          'The two-bit factor fit quantizes one singular component independently by side. It is a feasible numerical reference, '
          'not an optimum over compressed adapters. The unquantized rank comparisons use ordinary thin singular value decompositions. '
          'None of these rows contains a measured generation decision.')


if __name__=='__main__':
    values=verify([json.loads(s) for s in Path(sys.argv[1]).read_text().splitlines()])
    if sys.argv[2:] == ['--table']:tables(values)
    else:print(json.dumps(values,indent=1,sort_keys=True))
