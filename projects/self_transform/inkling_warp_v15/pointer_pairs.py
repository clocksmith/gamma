"""Pair each training request with a one-span change when its operation permits one."""
from collections import defaultdict
from desks import key
from mask import check
from call_language import USER,END,MODEL,TXT,trace


def contrast(language,tasks):
    by_role=defaultdict(set)
    calls=[]
    for d,desk in tasks.items():
        for r in desk['fit']:
            a,*args=language.text(r['goal'][:-1]).split('|')
            fields=[x.split('=',1) for x in args]
            i=len(r['ids'])+1-r['ids'][::-1].index(USER)
            seq=r['ids'][i:-3]
            text=language.text(seq)
            check(list(language.tokens(text))==seq,'exact text')
            for k,v in fields:by_role[a,k].add(v)
            calls.append((d,r,i,text,a,fields))
    table={}
    for d,r,i,text,a,f in calls:
        words=text.split()
        check(' '.join(words)==text,'spaces')
        candidates=[]
        for j,(k,v) in enumerate(f):
            terms=v.split()
            indexes=[z for z in range(len(words)) if words[z:z+len(terms)]==terms]
            if len(indexes)!=1:continue
            lo=indexes[0]
            for new in by_role[a,k]:
                if new==v or new in text or len(new.split())!=len(terms):continue
                b=words[:lo]+new.split()+words[lo+len(terms):]
                s=' '.join(b)
                body=a+''.join('|'+role+'='+(new if m==j else x) for m,(role,x) in enumerate(f))
                ids=r['ids'][:i]+list(language.tokens(s))+[END,MODEL,TXT]
                goal=list(language.tokens(body))+[END]
                if len(goal)>48 or len(ids)+len(goal)>256:continue
                alt=dict(case=r['case'],ids=ids,goal=goal)
                trace(language,d,alt)
                candidates.append((key(['single',r['case'],k,j,new]),alt))
        table[r['case']]=min(candidates)[1] if candidates else r
    check(len(table)==192,'fit')
    return table
