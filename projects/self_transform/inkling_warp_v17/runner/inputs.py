"""The same work can belong to different projects. Do not serialize a later answer."""
from pathlib import Path
from tokenizers import Tokenizer
import re,math
from collections import Counter
from prepare import canonical,read,digest,ids

SYSTEM='<|message_system|><|content_text|>'
USER='<|message_user|><|content_text|>'
MODEL='<|message_model|><|content_text|>'
END='<|end_message|>'
TOKENIZER='b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'
SOURCE='4d7ebf44abc8c9dc4c8a346ac7fcc62ecadb54f008e30d89906b4545036ab0f3'
MODES=['alone','together','set','plain','retrieve']
# The rehearsal is unrelated to the authored workload. It checks storage and reversal only.
def rehearsal():
    jobs={'sample1':dict(id='sample1',title='Book repair desk',question='Should we set aside this book for the workshop?'),
          'sample2':dict(id='sample2',title='Mountain photo curation',question='Would this image suit the exhibition?')}
    items=[
        ('sample1','The spine has split in half although all the pages are still in place.','11'),
        ('sample2','A close crop of a mushroom on the forest floor, without sky.','10'),
        ('sample1','The pencil marks rubbed out easily and the cover is clean.','00'),
        ('sample2','Two skiers talk at the base of the big peak. The summit is visible.','01'),
        ('sample1','The endpapers are torn and one loose sheet is tucked inside.',None),
        ('sample2','This view from the top shows the whole valley in the rain.',None)]
    return dict(jobs=jobs,items=[dict(id=f'try-{i}',job=j,text=x,**({'after':v} if v else {}))
                                 for i,(j,x,v) in enumerate(items)])


def nearest(earlier,text):
    def features(t):
        w=re.findall(r"[\w]+",t.casefold())
        return set(w)|{a+' '+b for a,b in zip(w,w[1:])}
    if not earlier:return []
    items=[(i,features(t)) for i,t in earlier]
    n=len(items)
    freq=Counter(s for _,v in items for s in v)
    def weight(s):
        return math.log1p((n+1)/(1+freq[s]))**2
    test=features(text)
    def key(item):
        i,v=item
        score=math.fsum(weight(s)for s in sorted(test&v))/math.fsum(weight(s) for s in sorted(test|v))
        return -score,i
    return sorted(i for i,_ in sorted(items,key=key)[:4])


def build(base,token_file,mode,data=None):
    assert mode in MODES and digest(base.read_bytes())==SOURCE
    initial=read(base)
    assert digest(token_file.read_bytes())==TOKENIZER
    tokenizer=Tokenizer.from_file(str(token_file))
    def enc(s):
        return tokenizer.encode(s,add_special_tokens=False).ids
    def msg(s):
        return enc(SYSTEM+s+END)
    toy=data is None
    queue=rehearsal() if toy else read(data)
    assert set(queue)=={'jobs','items'}
    n=4 if toy else 320
    if not toy:
        assert [x['id']for x in queue['items']]==ids()
    jobs=queue['jobs']
    assert len(jobs)==(2 if toy else 20)
    generic=('Help me make project decisions. Use the current item as evidence and follow my confirmed examples '
             'for this job. The projects may have different criteria. Only answer the question. Never carry out an action.')
    role=msg(generic)+msg('Thinking effort level: 0')
    def heads(job):
        assert set(job)=={'id','title','question'}
        intro=job['title']+'\n'+job['question']+'\n'
        return {k:msg(intro+tail)for k,tail in {
          'alone':'Decide for this project. Reply Yes or No.',
          'together':'Decide for projects A and B. Reply Yes or No for A, then Yes or No for B.',
          'set':'Which projects have a Yes answer? Reply None for neither, A or B for that project alone, or Both.'}.items()}
    headers={j:heads(x) for j,x in jobs.items()}
    g=initial['grammar']
    assert enc(' Yes')==[g['tokens']['1']] and enc(' No')==[g['tokens']['0']]
    for k,word in zip(['00','10','01','11'],['None','A','B','Both'],strict=True):
        v=enc(' '+word)
        assert len(v)==1
        g['tokens'][k]=v[0]
    g['parts']={'alone':[enc(MODEL+'Answer:')],'together':[enc(MODEL+'A:'),enc('\nB:')],'set':[enc(MODEL+'Answer:')]}
    assert len(g['end'])==1 and g['end']==enc(END)
    cases=[]
    feedback=[]
    earlier={k:[] for k in jobs}
    for i,x in enumerate(queue['items']):
        assert set(x)==({'id','job','text','after'} if i<n else {'id','job','text'})
        k=x['job']
        message=enc(USER+x['text']+END)
        assert len(message)<256 and '<|' not in x['text']
        near=nearest(earlier[k],x['text'])
        cases.append(dict(i=i,job=k,id=x['id'],text=x['text'],near=near,message=message))
        if i<n:
            assert x['after'] in ('00','01','10','11')
            earlier[k].append((i,x['text']))
            feedback.append(x['after'])
    assert len(cases)==(6 if toy else 480)
    assert all(len(v)==(2 if toy else 16) for v in earlier.values())
    return dict(chat=initial['chat'],recall=initial['recall'],grammar=g,role=role,mode=mode,toy=toy,
                cases=cases,headers=headers,feedback=feedback,definition={k:digest(canonical(v)) for k,v in jobs.items()})
