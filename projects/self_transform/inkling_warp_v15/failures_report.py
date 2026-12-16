"""Join public answer hashes to the recorded full and compact span decoders."""
from collections import Counter
from recount import read,RAW,require

CASES=('correct','operation only','role','too few','too many','different value')


def audit():
    f=read(RAW/'failures.json')
    a={k:[h,u,v] for r in read(RAW/'taps.json') if r['rule']=='response' for k,u,v,h in r['grades']}
    b={k:[h,u,v] for r in read(RAW/'read_grade.json') if r['depth']==6 and r['link']==.5 for k,u,v,w,h in r['rows']}
    data=f['rows']
    require(len(data)==128 and a.keys()==b.keys()=={k for k,x,y in data},'cases')
    for k,x,y in data:
        for answer,ref in zip((x,y),(a[k],b[k]),strict=True):
            h,act,e=answer
            require(e in CASES and [h,act,int(e in CASES[:2])]==ref,'original result')
            if e in CASES[:2]:require(act==int(e=='correct'),'operation')
    return f['fit'],data


def report():
    fit,data=audit()
    both=[r for r in data if all(z[2]!='correct' for z in r[1:])]
    print('# Exact matches and errors in two span decoders\n')
    print('| Requests | Method | Correct | Operation only | Wrong role with right values | Too few | Too many | Different values at right count | Any wrong operation |')
    print('|---|---|---:|---:|---:|---:|---:|---:|---:|')
    for source,label in [(data,'All'),(both,'Both missed')]:
        for i,name in enumerate(('Compact','Block six'),1):
            c=Counter(r[i][2] for r in source)
            print('|',' | '.join([label,name]+[str(c[k]) for k in CASES]+[str(sum(1-r[i][1] for r in source))]),'|')
    print('\nThe operation column at right overlaps the other columns.')
    print('\nBoth wrong on',len(both),'of',len(data), 'with identical answers on',sum(x[0]==y[0] for k,x,y in both),'of those.')
    print('Both chose the correct operation but failed on the fields on',sum(x[1] and y[1] for k,x,y in both),'of those.')
    print('Both got the value list wrong on',sum(x[2] in CASES[3:] and y[2] in CASES[3:] for k,x,y in both),'of those.')
    print('\nThe 192 fitting calls contain',sum(fit.values()),'target tokens including end markers.\n')
    for k,n in sorted(fit.items()):print('*',k,n,f'({100*n/sum(fit.values()):.1f}%)')


if __name__=='__main__':
    report()
