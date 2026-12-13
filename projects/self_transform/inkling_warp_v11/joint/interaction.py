"""Compare one composed decision with the effects of two separate calls."""
from pathlib import Path
import json,hashlib,math

def calc(records,items):
    indexed={(r['id'],r['arm']):r['margin'] for r in records}
    rows=[]
    for item in items:
        uid=item['id']
        x={a:indexed[uid,a] for a in ['base','A','B','R','AA','BB','RR','AB','AR','BR','BA']}
        expected=math.fsum((x['A'],x['B'],-x['base']))
        row=dict(id=uid,gold=item['gold'],margins=x,expected=expected,
                 delta=x['AB']-expected,disagreement=(x['AB']>0)!=(expected>0),
                 correct=[k for k,v in x.items() if (v>0)==(item['gold']=='YES')])
        rows.append(row)
    return dict(items=rows,correct=sum((r['expected']>0)==(r['gold']=='YES') for r in rows),
                errors=sum(r['disagreement'] for r in rows),
                max_abs=max(abs(r['delta']) for r in rows))
def main():
    root=Path('../../inkling_warp_v10')
    read=lambda p:json.loads(p.read_text())
    trace=list(map(json.loads,Path('trace.jsonl').read_text().splitlines()))
    assert trace[0]['event']=='loaded' and trace[0]['threads']==6
    assert trace[1]['bytes']==3*258048 and trace[1]['event']=='adapters'
    for label,name in zip('ABR',('intake','appeal','release'),strict=True):
        data=(root/(name+'.f32')).read_bytes()
        assert hashlib.sha256(data).hexdigest()==trace[1]['sha'][label]
    assert trace[2]['event']=='packed' and trace[2]['tokens']>trace[2]['nodes']
    assert trace[-1]['event']=='done' and len(trace)==15
    for arm,event in zip(('base','A','B','R','AA','AB','AR','BB','BR','RR','BA'),trace[3:-1],strict=True):
        assert event['event']=='condition' and event['n']==16 and event['arm']==arm
        assert event['seconds']>0 and event['active']==(len(arm) if arm!='base' else 0)
    observations=list(map(json.loads,Path('ablation.jsonl').read_text().splitlines()))
    report=calc(observations,read(root/'validation.json')['intake+appeal'])
    report['wall_s']=trace[-1]['seconds']
    report['peak_kib']=max(r['rss_kib'] for r in trace)
    report['scoring_s']={e['arm']:e['seconds'] for e in trace[3:-1]}
    print(json.dumps(report,indent=2,sort_keys=True,allow_nan=False))
if __name__=='__main__':main()
