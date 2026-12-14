"""Two transparent outside solvers. Both must produce a whole valid function."""
import math,re,json
from collections import Counter
from policy_data import corpus,render
from check_policy import pointwise

# A hand dictionary written from the rule definitions with development scenes visible.
# Deliberately a strong, non-blind control. Keep it fixed for any prospective comparison.
PHRASES={
 'A':('spare reserve stockpile shortfall expect turnout forecast busier heavier demand risk prediction enough need',
      'promise overpromis commit guarantee lend loan safe stocktake pledge support certif vouch doubt disput',
      'differ disagree discrepancy mismatch conflict diverge distance separate gap apart reconcile competing magnitude',
      'consignment crate nonoverlap distinct pool combine pack all bring together every disjoint different shipment nonintersect'),
 'B':('privacy private restricted duty confidential sensitive person protect individual secret sealed identity welfare expose',
      'independen witness each separately same parallel identical observed clerk own observer watched',
      'instrument calibrat standard accuracy reference meter sensor gauge scale equipment device scanner validation',
      'preview visitor preliminary public unfinished draft glimpse fair street community provisional open dashboard early peek')}
def words(text):
    return re.findall(r'[a-z]+',text.lower())


def features(text):
    z=words(text)
    return Counter(z+[s[j:j+4] for word in z for s in ['_'+word+'_'] for j in range(len(s)-3)])


def solver(data):
    corpus_features={skill:[(row['labels'][ix],features(row['text'])) for row in data[skill+'-FIT']]
                     for ix,skill in enumerate('AB')}
    def choose(text,skill,method):
        if method=='terms':
            w=words(text)
            s=[sum(any(x.startswith(a) for x in w) for a in q.split()) for q in PHRASES[skill]]
            return s.index(max(s))
        items=corpus_features[skill]
        if method!='retrieve':raise ValueError('method')
        x=features(text)
        d=Counter(k for _,v in items for k in v)
        weight={k:math.log((1+len(items))/(1+n))**2 for k,n in d.items()}
        def inner(a,b):return sum(n*b[k]*weight.get(k,0) for k,n in a.items())
        def cosine(y):return inner(x,y)/math.sqrt(max(inner(x,x)*inner(y,y),1.e-24))
        return max(items,key=lambda pair:cosine(pair[1]))[0]
    return choose


def solution(report,skills,method,choose):
    items=report.splitlines()
    if len(items)!=len(skills):raise ValueError('missing clause')
    tags={s:choose(text,s,method) for s,text in zip(skills,items,strict=True)}
    return tags.get('A'),tags.get('B')


def score(data):
    choose=solver(data)
    out={}
    for method in ('terms','retrieve'):
        for job in ('A','B','AB'):
            values={}
            for row in data[job+'-DEV']:
                guess=solution(row['text'],job,method,choose)
                z=pointwise(render(*guess),*row['labels'])
                values[row['key']]=dict(choice=guess,hits=z['hits'],correct=z['passed'])
            out[job+'-'+method]=values
    return out


if __name__=='__main__':print(json.dumps(score(corpus()),sort_keys=True,indent=1))
