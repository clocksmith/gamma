"""Rescore the prediction for the frozen punctuation comparison without any model code."""
from pathlib import Path
import json, sys

KEYS=('base','syntax','shots','teacher','rank4','q2','fwht','shift','real','cross',
      'no-both','no-wave','no-spin','sibling','C','P','U','L0')
FAMILY=('no-both','no-wave','no-spin','sibling')
def read(p):return json.loads(Path(p).read_bytes())
def check(x,msg):
    if not x:raise ValueError(msg)
def gap(x):return x['comma']-x['colon']


def score(cues,gen,images):
    start=read(gen/'closing.json')
    end=read(cues/'close.json')
    check(end['root']==start['root'] and start['whole']==end['start'],'model hash')
    check(tuple(end['labels'])==KEYS[:-4],'labels')
    expected=read(images)
    traces={k:read(cues/(k+'.json')) for k in KEYS}
    context=traces['base']['input']
    names=set(end['stems'])
    check(len(names)==8 and end['stems']['paddle']==[3446,220,40733,7,64],'cases')
    check({x['input'] for k,x in traces.items() if k not in ('shots','syntax','L0')}=={context},'context')
    check(len({traces[k]['input'] for k in ('base','shots','syntax')})==3,'controls')
    for k,x in traces.items():
        check(x['name']==k and set(x['rows'])==names,'items')
        if k!='L0':
            check(x['site']==end['root'],'return')
            check(x['images']==({i:v[k] for i,v in expected.items()} if k in ('C','P','U') else {}),'images')
            if k in (*FAMILY,'shift','real','cross'):
                known=read(gen/(k+'.json'))['action']['install']['states']
                check(x['action']['install']['states']==known and x['action']['undo']['states']==end['root'],'edit states')
        for z in x['rows'].values():
            check(len(z['digest'])==64 and len(z['top'])==len(z['scores'])==len(set(z['top']))==3,'top3')
            check(z['scores']==sorted(z['scores'],reverse=True) and z['gap']==z['scores'][0]-z['scores'][1],'top score')
            for j,word in ((11,'comma'),(25,'colon')):
                if j in z['top']:check(z[word]==z['scores'][z['top'].index(j)],'candidate score')
                else:check(z[word]<=z['scores'][-1],'candidate threshold')
    cases={}
    for k in sorted(names):
        x={a:b['rows'][k] for a,b in traces.items()}
        same=lambda label:x[label]['prior']==x[label]['top'][0]
        exact=all(same(a) for a in FAMILY)
        check(x['C']['digest']==x['sibling']['digest'],'full logits')
        for u in ('comma','colon'):
            check(x['no-wave'][u]+x['no-spin'][u]-x['no-both'][u]==x['L0'][u],'additive checksum')
        d={a:gap(v) for a,v in x.items()}
        top={a:v['top'][0] for a,v in x.items()}
        residual=d['P']-d['L0']
        composition=d['sibling']-d['P']
        check(abs(d['L0']+residual+composition-d['sibling'])<1e-10,'sum')
        cases[k]=dict(exact=exact,top=top,gaps=d,downstream=residual,composition=composition,
                     flip=exact and [top[a] for a in FAMILY]==[25,25,25,11],
                     disagreements=[a for a,z in x.items() if z['prior'] is not None and not same(a)])
    check(all(abs(v['U']['relative_norm']-1)<=.001 for v in expected.values()),'movement')
    return dict(precursor_match=sum(z['exact'] for z in cases.values()),
                peeled=[k for k,z in cases.items() if z['flip']],
                elapsed=end['elapsed'],root=end['root'],whole=end['start'],cases=cases)


if __name__=='__main__':
    print(json.dumps(score(*map(Path,sys.argv[1:])),sort_keys=True,indent=1,allow_nan=False))
