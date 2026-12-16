"""Build six open development tasks. Run only on the grading host."""
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sys

INPUT='971e93bbc8bb52a5a5a02ee8ac0df6729fedf1d39b76eabb593df51bd45f16a9'
JUDGE='ba2badaaa74142c91894c0bb5b4312f1c22de4ebb73ea0854157005f44a2651e'
TOKEN='b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'
DESKS={
    'agenda':'alarm_set calendar_query calendar_set calendar_remove datetime_query datetime_convert',
    'inbox':'email_query email_querycontact email_sendemail lists_createoradd lists_remove',
    'media':'play_audiobook play_music play_game play_podcasts play_radio',
    'travel':'transport_query transport_ticket transport_traffic transport_taxi weather_query',
    'local':'recommendation_events recommendation_locations takeaway_query takeaway_order cooking_recipe',
    'general':'qa_factoid qa_definition qa_stock qa_currency news_query iot_hue_lightchange',
}
METHODS=('catalog','atlas','near')
USER='<|message_user|><|content_text|>'
END='<|end_message|>'
MODEL='<|message_model|><|content_text|>'
SYS='<|message_system|><|content_text|>'
HEAD=('Parse this assistant request into one MASSIVE call. '
      'Use intent|slot=value|slot=value with the original English names. '
      'Copy each value exactly, in mention order. Return only the call.')
TAIL=END+SYS+'Thinking effort level: 0'+END


def key(value):
    return sha256(json.dumps(value,separators=(',',':'),sort_keys=True,ensure_ascii=False).encode()).hexdigest()


def inputs(folder):
    f=json.loads((folder/'slot-inputs.json').read_bytes())
    g=json.loads((folder/'slot-judge.json').read_bytes())
    assert key(f)==INPUT and key(g)==JUDGE
    assert set(f)==set(g)=={'fit','dev'} and len(f['dev'])==128 and len(f['fit'])==256
    assert f['fit']==g['fit']
    assert all(sorted(r)==['case','ids','text'] for r in f['dev'])
    lookup={k:d for d,names in DESKS.items() for k in names.split()}
    assert len(lookup)==32==sum(len(v.split()) for v in DESKS.values())
    assert Counter(r['action'] for r in f['fit'])=={k:8 for k in lookup}
    assert Counter(r['action'] for r in g['dev'])=={k:4 for k in lookup}
    on={r['case']:lookup[r['action']] for r in g['dev']}
    for desk,group in DESKS.items():
        fit=[]
        val=[]
        for action in group.split():
            a=sorted((r for r in f['fit'] if r['action']==action),
                     key=lambda r:key(['desks-v1',r['case']]))
            fit+=a[:6]
            val+=a[6:]
        dev=[r for r in f['dev'] if on[r['case']]==desk]
        assert len(dev)==4*len(group.split())
        yield desk,fit,val,dev


def features(text):
    terms=re.findall(r"[\w']+",text.lower())
    return Counter(terms+[a+' '+b for a,b in zip(terms,terms[1:])]
                   +['~'+x[j:j+n] for x in terms for n in (3,4,5) for j in range(len(x)-n+1)])


def index(fit):
    df=Counter(a for r in fit for a in features(r['text']))
    def vector(row):
        f={k:(1+math.log(n))*(1+math.log((len(fit)+1)/(df[k]+1)))
           for k,n in features(row['text']).items() if k in df}
        d=math.sqrt(math.fsum(a*a for a in f.values())) or 1.
        return {k:v/d for k,v in f.items()}
    vec={r['case']:vector(r) for r in fit}
    def rank(row):
        w=vector(row)
        score=lambda x:math.fsum(v*w.get(k,0) for k,v in vec[x['case']].items())
        return sorted(fit,key=lambda x:(-score(x),x['case']))
    return rank


def prepare(folder,tokenizer,out):
    from tokenizers import Tokenizer
    assert sha256(tokenizer.read_bytes()).hexdigest()==TOKEN
    t=Tokenizer.from_file(str(tokenizer))
    enc=lambda s:t.encode(s,add_special_tokens=False).ids
    export={}
    for name,fit,val,dev in inputs(folder):
        fields=sorted({k for r in fit for k,_ in r['args']})
        actions=sorted(DESKS[name].split())
        prompt=SYS+HEAD+' Actions: '+', '.join(actions)+'. Example fields: '+', '.join(fields)+'.'+TAIL
        atlas=[next(r for r in fit if r['action']==a) for a in actions]
        rank=index(fit)
        def query(r):return USER+r['text']+END+MODEL
        def pack(r,mode,kind):
            assert r['ids']==enc(SYS+HEAD+TAIL+query(r))
            ex={'catalog':[],'atlas':atlas,'near':rank(r)[:4]}[mode]
            prefix=prompt+''.join(query(x)+x['target']+END for x in ex)
            ids=enc(prefix+query(r))
            item=dict(case=r['case'],ids=ids)
            if kind!='dev':
                assert r['goal']==enc(r['target']+END) and r['goal'][-1]==200010
                item['goal']=r['goal']
            assert len(ids)+48<=1024
            return item
        group={'fit':[pack(r,'catalog','fit') for r in fit]}
        for split,data in (('val',val),('dev',dev)):
            group[split]={k:[pack(r,k,split) for r in data] for k in METHODS}
        train=group['fit']+group['val']['catalog']
        sizes=sorted([len(r['ids'])+len(r['goal'])-1 for r in train],reverse=True)
        assert max(sizes)<=512 and sum(sizes[:4])<=900
        assert len(set(v['case'] for v in train+dev))==len(train)+len(dev)
        export[name]=group
        print(name,len(fit),len(val),len(dev),max(sizes),*[max(len(r['ids']) for r in group['dev'][m]) for m in METHODS])
    body=json.dumps(export,sort_keys=True,separators=(',',':'))+'\n'
    with out.open('x') as f:f.write(body)
    print(sha256(body.encode()).hexdigest(),out.name,sep='  ')


if __name__=='__main__':
    prepare(*map(Path,sys.argv[1:]))
