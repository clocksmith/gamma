"""Additional development diagnostic after the shared attention result."""
from pathlib import Path
import json
import sys
from desks import DESKS
from desk_report import verified
from recount import RAW,read,require


def classify(answer,parts):
    if not answer['valid']:return 'invalid'
    if not parts['length']:return 'too few' if parts['change']<0 else 'too many'
    if not parts['bag']:return 'value'
    if not parts['values']:return 'order'
    if not parts['names']:return 'role'
    if not answer['action']:return 'operation'
    return 'solved'


def report(label):
    scores=verified(label,[d+'_shared' for d in DESKS])[1]
    extra=read(RAW/(label+'.parts.json'))
    cases=[]
    for row in extra:
        for grade in scores.pop(row['arm']):
            flags=row['extra'].pop(grade['case'])
            require(grade['fields']==(flags['names'] and flags['values'])
                    and (not flags['values'] or flags['bag'] and flags['length']),'fields')
            require((flags['change']==0)==flags['length'],'count')
            result=classify(grade,flags)
            require((result=='solved')==grade['exact'],'call')
            cases.append((grade['action'],result))
        require(not row['extra'],'cases')
    require(not scores and len(cases)==128,'no missing')
    from assistant_controls import combined
    _,m=combined()
    grades=read(RAW/(label+'.score.json'))
    trial=tuple({r['case'] for q in grades for r in q['grade'] if r[k]} for k in ('action','fields'))
    novel=set.intersection(*trial)-set.union(*(set.intersection(*v) for v in m.values()))
    pool=[*m.values(),trial]
    print('# Earliest remaining error after granting an operation match\n')
    names=['invalid','too few','too many','value','order','role','operation','solved']
    print('| Operation |',' | '.join(names),'|')
    print('|---|'+'---:|'*len(names))
    for target in [True,False,None]:
        rows=[v for got,v in cases if target is None or got==target]
        print('|',{True:'Right',False:'Wrong',None:'Any'}[target],'|',
              ' | '.join(str(rows.count(k)) for k in names),'|')
    print('\nMutually exclusive from left to right. Too few and too many refer to field count. Value requires a wrong multiset at the right count. Order requires matching multisets. Role requires the same values in order.')
    print('\nNew successes outside the earlier 73 sources',len(novel))
    print('Best fixed combination among all 74 sources',max(len(u[0]&v[1]) for u in pool for v in pool))


if __name__=='__main__':
    label,*args=sys.argv[1:]
    if args:
        import desk_parts
        desk_parts.METHODS=('shared',)
        separate=desk_parts.separate
        def more(text,ended,row):
            grade,flags=separate(text,ended,row)
            flags['change']=text.count('|')-len(row['args']) if grade['valid'] else None
            return grade,flags
        desk_parts.separate=more
        data=desk_parts.decompose(label,*map(Path,args))
        print(json.dumps(data,sort_keys=True,separators=(',',':')))
    else:
        report(label)
