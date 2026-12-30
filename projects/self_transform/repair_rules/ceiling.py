"""REPAIR-RULES.md, the ceiling: how many wrong drafts does ANY single edit on the fixed list repair, in hindsight? Counts only. No rule is learned.
usage: ceiling.py KEY.jsonl DATABASES ANSWERS.jsonl MARKS.json GROUPS.json | ceiling.py --test      (beside grade.py)"""
import json,re,sys,sqlite3,collections,hashlib,itertools,tempfile,os
from pathlib import Path
from multiprocessing import Pool
import grade
grade.SECONDS=5
TOK=re.compile(r"'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|`[^`]*`|[A-Za-z_][\w]*(?:\.(?:[A-Za-z_]\w*|\*|\"[^\"]*\"|`[^`]*`))?|\d+(?:\.\d+)?|<=|>=|<>|!=|==|\|\||\S")
KEY=set('SELECT DISTINCT FROM WHERE GROUP BY ORDER HAVING LIMIT OFFSET JOIN LEFT RIGHT INNER OUTER CROSS NATURAL ON AS AND OR NOT IN LIKE BETWEEN IS NULL EXISTS UNION ALL INTERSECT EXCEPT ASC DESC COUNT SUM AVG MIN MAX CASE WHEN THEN ELSE END CAST'.split())
def columns(file,sql):
    """The columns of the tables that the draft names."""
    have={r[0].lower() for r in grade.rows(file,"select name from sqlite_master where type='table'")}; said={x.strip('"`').lower() for x in TOK.findall(sql)}
    return {c[1] for n in have&said for c in grade.rows(file,f'pragma table_info("{n}")')}
def variants(sql,cols=()):
    """Every query that one edit makes, as (kind, query). cols are more columns to count."""
    t=TOK.findall(sql); u=[x.upper() for x in t]; n=len(t); dep=[]; d=0; out=[]
    for x in t:
        if x==')': d-=1
        dep.append(d)
        if x=='(': d+=1
    def put(kind,i,j,new): out.append((kind,' '.join(t[:i]+new+t[j:])))
    def until(i,stop):                                                                               # the end of the clause that starts at i
        for j in range(i,n):
            if dep[j]<dep[i] or dep[j]==dep[i] and u[j] in stop: return j
        return n
    SET={'UNION','INTERSECT','EXCEPT'}; TAIL=SET|{'GROUP','ORDER','HAVING','LIMIT'}
    names=sorted({t[i] for i in range(n) if re.match(r'[A-Za-z_`]',t[i]) and u[i] not in KEY and not t[i].endswith('*') and not(i+1<n and t[i+1]=='(')}|{'"'+c+'"' for c in cols})
    for i in range(n):
        if u[i]=='SELECT':
            dis=i+1<n and u[i+1]=='DISTINCT'; put('distinct off' if dis else 'distinct on',i+1,i+2 if dis else i+1,[] if dis else ['DISTINCT']); a=i+2 if dis else i+1; b=until(a,SET|{'FROM'}) if a<n else n
            cut=[a-1]+[j for j in range(a,b) if t[j]==',' and dep[j]==dep[i]]+[b]; col=[t[x+1:y] for x,y in zip(cut,cut[1:])]; glue=lambda C:[z for m,c in enumerate(C) for z in ([','] if m else [])+c]
            if len(col)>1:
                put('drop first column',a,b,glue(col[1:])); put('drop last column',a,b,glue(col[:-1]))
                for x,y in itertools.combinations(range(len(col)),2): c=list(col); c[x],c[y]=c[y],c[x]; put('swap columns',a,b,glue(c))
        if u[i]=='ORDER' and i+1<n and u[i+1]=='BY':
            a=i+2; b=until(a,SET|{'LIMIT'}) if a<n else n; cut=[a-1]+[j for j in range(a,b) if t[j]==',' and dep[j]==dep[i]]+[b]
            for x,y in zip(cut,cut[1:]):
                if y>x+1: last=u[y-1]; put('direction',y-1 if last in('ASC','DESC') else y,y,['ASC'] if last=='DESC' else ['DESC'])
        if u[i]=='LIMIT': put('no limit',i,until(i,SET) if i+1<n else n,[])
        if u[i]=='COUNT' and i+2<n and t[i+1]=='(':
            j=next((j for j in range(i+2,n) if t[j]==')' and dep[j]==dep[i]),n)
            if t[i+2]=='*': [put('count',i+2,j,['DISTINCT',c]) for c in names]
            elif u[i+2]=='DISTINCT': put('count',i+2,j,['*']); put('count',i+2,i+3,[])
            else: put('count',i+2,i+2,['DISTINCT']); put('count',i+2,j,['*'])
        if u[i]=='JOIN':
            a=i
            while a and u[a-1] in('LEFT','OUTER','INNER'): a-=1
            put('join',a,i,[] if 'LEFT' in u[a:i] else ['LEFT'])
        if t[i] in('<','>','<=','>='): put('bound',i,i+1,[t[i][0] if len(t[i])>1 else t[i]+'='])
        if t[i] in('=','==') and i+1<n and t[i+1][0] in '\'"': put('equals or like',i,i+2,['LIKE',t[i+1][0]+'%'+t[i+1][1:-1]+'%'+t[i+1][0]])
        if u[i]=='LIKE' and i+1<n and t[i+1][0] in '\'"' and not(i and u[i-1]=='NOT'): put('equals or like',i,i+2,['=',t[i+1][0]+t[i+1][1:-1].strip('%')+t[i+1][0]])
        if u[i]=='INTERSECT' and dep[i]==0:
            x=next((j for j in range(i) if u[j]=='WHERE' and dep[j]==0),None); y=next((j for j in range(i+1,n) if u[j]=='WHERE' and dep[j]==0),None)
            if x is not None and y is not None: [put('intersect',x+1,n,['(']+t[x+1:i]+[')',w,'(']+t[y+1:until(y+1,TAIL)]+[')']) for w in('OR','AND')]
        if u[i]=='WHERE' and dep[i]==0 and 'INTERSECT' not in u:
            e=until(i+1,TAIL) if i+1<n else n; h=[j for j in range(i+1,e) if u[j] in('AND','OR') and dep[j]==0]
            for j in h:
                if not(u[j]=='AND' and 'BETWEEN' in u[max(i,j-3):j]): out.append(('intersect',' '.join(t[:j]+t[e:]+['INTERSECT']+t[:i+1]+t[j+1:]))) if e==n else None
    return list(dict.fromkeys(out)),' '.join(t)
def same(gold_sql,gold,got): return gold==got if grade.ORDER.search(gold_sql) else collections.Counter(gold)==collections.Counter(got)
def job(a):
    i,file,gold_sql,reply=a; gold=grade.rows(file,gold_sql); sql=next(iter(grade.queries(reply)),''); V,plain=variants(sql,columns(file,sql)); state='wrong rows'
    try: state='nothing' if not grade.rows(file,sql) else state
    except Exception: state='fails'
    def ok(q):
        try: return same(gold_sql,gold,grade.rows(file,q))
        except Exception: return False
    return i,ok(sql),ok(plain),state,not gold,sorted({k for k,q in V if ok(q)}),len(V)
def test():
    with tempfile.TemporaryDirectory() as d:
        p=d+'/a.sqlite'; c=sqlite3.connect(p); c.executescript("create table s(id int,name text,city text,age int);insert into s values(1,'Ann','Rome',20),(2,'Bob','Rome',30),(3,'Cid','Oslo',30),(4,'Ann','Oslo',40),(5,'Eve',null,30);create table e(sid int,c text);insert into e values(1,'x'),(1,'y'),(2,'x'),(3,'y');"); c.commit(); c.close()
        T=[('distinct on','SELECT DISTINCT name FROM s','SELECT name FROM s'),('distinct off','SELECT name FROM s','SELECT DISTINCT name FROM s'),('drop last column','SELECT name FROM s','SELECT name, age FROM s'),('drop first column','SELECT age FROM s','SELECT name, age FROM s'),('swap columns','SELECT age, name FROM s','SELECT name, age FROM s'),
           ('direction','SELECT id FROM s ORDER BY age DESC, id','SELECT id FROM s ORDER BY age, id'),('no limit','SELECT name FROM s ORDER BY id','SELECT name FROM s ORDER BY id LIMIT 1'),('count','SELECT count(DISTINCT city) FROM s','SELECT COUNT(*) FROM s'),('count','SELECT count(*) FROM s','SELECT COUNT(DISTINCT s.city) FROM s'),
           ('join','SELECT s.name, count(e.c) FROM s LEFT JOIN e ON s.id = e.sid GROUP BY s.id','SELECT s.name, COUNT(e.c) FROM s JOIN e ON s.id = e.sid GROUP BY s.id'),('bound','SELECT id FROM s WHERE age >= 30','SELECT id FROM s WHERE age > 30'),('equals or like',"SELECT id FROM s WHERE name LIKE '%n%'","SELECT id FROM s WHERE name = 'n'"),
           ('intersect',"SELECT sid FROM e WHERE c='x' INTERSECT SELECT sid FROM e WHERE c='y'","SELECT sid FROM e WHERE c = 'x' AND c = 'y'"),('intersect',"SELECT id FROM s WHERE city='Rome' OR city='Oslo'","SELECT id FROM s WHERE city = 'Rome' INTERSECT SELECT id FROM s WHERE city = 'Oslo'")]
        for k,g,r in T: x=job(('q',p,g,r)); assert not x[1] and not x[2] and k in x[5],(k,x)
        x=job(('q',p,'SELECT name FROM s','SELECT name FROM s')); assert x[1] and x[2]; x=job(('q',p,'SELECT avg(age) FROM s','SELECT city FROM s')); assert not x[5]; x=job(('q',p,'SELECT id FROM s','SELECT nix FROM s')); assert x[3]=='fails'
        s="SELECT T1.name, (SELECT COUNT(*) FROM e WHERE e.sid = T1.id) FROM s AS T1 WHERE name != 'O''Neil, Jr' AND id IN (SELECT sid FROM e) ORDER BY age LIMIT 3"; V,p1=variants(s); assert re.sub(r'\s','',p1)==re.sub(r'\s','',s) and len({k for k,_ in V})>=6; print('PASS',len(T)+4,'checks')
if __name__=='__main__':
    if sys.argv[1]=='--test': test(); sys.exit()
    K,D,A,M,G=sys.argv[1:]; assert Path(K).name=='development-key.jsonl'; key={r['id']:r for r in grade.lines(K)}; ans={r['id']:r['answer'] for r in grade.lines(A)}; marks=json.load(open(M))['written']; grp=json.load(open(G)); D=Path(D); assert set(key)==set(ans)==set(marks)==set(grp) and len(key)==1217
    grade.pinned(D,{r['db_id'] for r in key.values()}); W=sorted(i for i,v in marks.items() if not v); assert len(W)==349
    with Pool(3) as p: R=p.map(job,[(i,str(D/key[i]['db_id']/f"{key[i]['db_id']}.sqlite"),key[i]['gold'],ans[i]) for i in W],4)
    fix=[r for r in R if r[5]]; half=lambda i:hashlib.sha256(('fold|'+'|'.join(grp[i])).encode()).digest()[0]&1
    print('wrong drafts',len(R),'| right when run again',sum(r[1] for r in R),'| right after only respacing',sum(r[2] for r in R),'| variants',sum(r[6] for r in R)); print('CEILING, repaired by any single edit:',len(fix),'of',len(R),'| bar 53')
    print('by what running shows',{s:(sum(r[3]==s for r in fix),sum(r[3]==s for r in R)) for s in('fails','nothing','wrong rows')},'| of the repaired, the key returns nothing for',sum(r[4] for r in fix))
    print('by kind (one draft can count for several)',dict(collections.Counter(k for r in fix for k in r[5]).most_common())); print('only one kind repairs it',dict(collections.Counter(r[5][0] for r in fix if len(r[5])==1).most_common()))
    c=collections.Counter(grp[r[0]][0] for r in fix); print('databases',len(c),'of',len({g[0] for g in grp.values()}),'| most from one',max(c.values(),default=0),'| key groups',len({tuple(grp[r[0]]) for r in fix}),'of',len({tuple(grp[r[0]]) for r in R}))
    S=[collections.defaultdict(set) for _ in(0,1)]; [S[half(r[0])][k].add(tuple(grp[r[0]])) for r in fix for k in r[5]]
    for m in(1,2,3): print('kinds that repaired',m,'or more key groups in the other half:',sum(any(len(S[1-half(r[0])][k])>=m for k in r[5]) for r in fix),'| halves',[sum(half(r[0])==h for r in R) for h in(0,1)])
