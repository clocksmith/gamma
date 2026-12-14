"""Recount all template and external decisions, with matched denominators and independent ceiling."""
from pathlib import Path
import json,math
from collections import Counter
import score,certify

EXTRA=['focused','actual','majority','Site','Finance','Safety']
LEXICAL=['ridge','contrast','role_ridge','role_contrast']
SCALE=['fp16','q16','icl4','icl8']
def read(n):return score.decode(Path(n).read_text())
def lines(n):return list(score.read_lines(Path(n)))

def grade(data,margins,text):
    # Restrict the original independent scorer to the one new task, without
    # altering the enrollment decision, denominators, integration or thresholds.
    prev=score.TASKS
    try:
        score.TASKS=('S3',)
        out=score.score(data,[r for r in margins if r['arm'] in SCALE])['tasks']['S3']
        pairs=list(score.index_data(data)[0]['S3','val'].values())
    finally:score.TASKS=prev
    cells={r['id']:r['cell'] for r in data if r['split']=='val'}
    values={}
    for source,allowed in [(margins,EXTRA),(text,LEXICAL)]:
        for r in source:
            if source is margins and r['arm'] in SCALE:continue
            a,u,v=r['arm'],r['id'],r['margin']
            assert set(r)=={'arm','id','margin'} and a in allowed and u in cells
            assert type(v) in (int,float) and math.isfinite(v) and abs(v)<=60 and (a,u) not in values
            values[a,u]=v
    assert len(values)==32*(len(EXTRA)+len(LEXICAL))
    for name in ['focused']+LEXICAL:
        out['arms'][name]=score.metrics([(values[name,r['YES']],values[name,r['NO']]) for r in pairs])
    def fact(k,u):return int(values[k,u]>0)
    out['readers']={}
    for a,qs in [('two',['actual','majority']),('four',['actual','Site','Finance','Safety'])]:
        results={}
        hits=Counter()
        all_right=0
        for uid,c in cells.items():
            gold=list(map(int,c))
            y=[fact(q,uid) for q in qs]
            if a=='two':
                gold=[gold[0],int(sum(gold[1:])>=2)]
                results[uid]=y[0]^y[1]
            else:
                results[uid]=y[0]^int(sum(y[1:])>=2)
            all_right+=int(gold==y)
            for q,k,v in zip(qs,gold,y,strict=True):hits[q]+=int(k==v)
        correct=sum(results[r['YES']]+1-results[r['NO']] for r in pairs)
        complete=sum(results[r['YES']]==1 and results[r['NO']]==0 for r in pairs)
        out['readers'][a]=dict(correct=correct,complete_pairs=complete,component_correct=dict(hits),
                                all_right=all_right,cancelled=correct-all_right,answers=results)
    return out

def times(raw,layout,rows):
    assert raw[0]['event']=='loaded' and raw[0]['threads']==6 and raw[-1]['event']=='done'
    hashes=[r['sha'] for r in raw if r['event'] in ('fp16','q16')]
    assert hashes==['97a41bc4f38e33dcdfaee7315ff22a027e017d9809624f4b73f09f100be054c3',
                    '51e490207c57a547e6e3c4e10857bf19cfc0ac8a200900f00ce7c5de9e92bdd8',
                    'cee4f01dbf7c62633aa26a1784b45be273148e83dad9cb7e40e18bd04c5c537f',
                    '54c40975603b20ce5abf9e4cfe6c5dd18c0246018c1c2d813f76f28a52edc752']
    totals={}
    scored=iter(r for r in raw if r['event']=='scored')
    for arm,split in [('fp16','val'),('q16','fit'),('q16','val'),('icl4','val'),('icl8','val')]+[(a,'val') for a in EXTRA]:
        shots={'icl4':4,'icl8':8}.get(arm,0)
        visits=layout[arm] if arm in EXTRA else layout[f'S3-{split}-{shots}']['batches']
        total=Counter()
        ids=[]
        for j,b in enumerate(visits):
            x=next(scored)
            assert x['arm']==arm and x['split']==split and x['j']==j
            assert b['tokens']==x['tokens'] and b['nodes']==x['nodes'] and b['longest']<=512
            if 'ids' in b:assert x['ids']==b['ids']
            else:assert len(x['ids'])==b['n']
            ids.extend(x['ids'])
            total['cases']+=len(x['ids'])
            for i in ('tokens','nodes','prep_ns','forward_ns'):
                assert x[i]>0
                total[i]+=x[i]
        assert ids==[r['id'] for r in rows if r['split']==split]
        totals[arm if split=='val' else 'fit']=total
    assert next(scored,None) is None
    for a,labels in [('two',['actual','majority']),('four',['actual','Site','Finance','Safety'])]:
        totals[a]=sum((totals[q] for q in labels),Counter())
    return totals

if __name__=='__main__':
    rows=read('data.json')
    assert read('geometry.json')==json.loads(json.dumps(certify.certify('data.json')))
    summary=grade(rows,lines('margins.jsonl'),lines('text.jsonl'))
    summary['costs']=times(lines('trace.jsonl'),read('layout.json'),rows)
    print(json.dumps(summary,allow_nan=False,indent=2,sort_keys=True))
