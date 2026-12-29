"""D with the full training bank on both sides; only the 39 examples dropped on the nine tenths are masked, by row.
python3 dfull.py retention.py TRAIN DEV DB. Totals only."""
import sys,json,importlib.util,collections
from pathlib import Path
s=importlib.util.spec_from_file_location('ret',sys.argv[1]);M=importlib.util.module_from_spec(s);sys.modules['ret']=M;s.loader.exec_module(M)
R,_=M.load_rival_module();run=R.engine(Path(sys.argv[4]))
A=list(R.rows(json.load(open(sys.argv[2])),'train'));keep=[i for i in range(len(A)) if i%10]
bank=[A[i] for i in keep];none=frozenset()
st,rk=M.build_all_rankers(R,bank);_,ver=M.collect_clean_questions(A[::10],R,run);ok=collections.Counter();bad=collections.Counter()
for q,ref in ver:
    pat,val=st['parse'](q)
    for i in rk['nearest3'](q,none):
        r=run(st['transfer'](i,pat,val))
        if r=='cap':continue
        (ok if r==ref else bad)[i]+=1
drop=frozenset(keep[i] for i in bad if ok[i]+bad[i]>=2 and bad[i]>ok[i])
_,full=M.build_all_rankers(R,A);_,dev=M.collect_clean_questions(list(R.rows(json.load(open(sys.argv[3])),'dev')),R,run)
near=full['nearest3'];d=same_text=0
for q,_ in dev:
    a,b=near(q,none),near(q,drop)
    if a!=b:
        d+=1;f=lambda x:[(A[i][0],R.render(A[i][3][0],A[i][2])) for i in x];same_text+=f(a)==f(b)
print({'bank':len(A),'dropped':len(drop),'clean':len(dev),'D_full':d,'of these with identical text':same_text})
