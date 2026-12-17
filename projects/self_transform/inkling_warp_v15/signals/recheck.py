"""Recount every choice and score on the recorded proposals without loading a model."""
import json
from pathlib import Path
from hashlib import sha256
import sys

ROOT=Path(__file__).resolve().parent
REF=ROOT.parent/'preview'
sys.path.insert(0, str(REF))
from adjudicate import CHECKS,score
NAMES=('keep','odds','terminal','concat','difference','early','early_terminal')


def verify(directory,name):
    for line in (directory/name).read_text().splitlines():
        h,p=line.split('  ',1)
        assert sha256((directory/p).read_bytes()).hexdigest()==h, p


def read(p):
    return json.loads(p.read_bytes())


def replay():
    for name in ('FREEZE','SUPPORT','EVIDENCE'):
        verify(ROOT,name+'.sha256')
    files=ROOT/'receipts/packets'
    verify(files,'FILES.sha256')
    choice=read(files/'selection.json')
    panel=ROOT/'receipts/review'
    table=read(panel/'proposals.json')['checks']
    report=read(panel/'grade.json')
    items=read(REF/'requests.json')
    actual=read(REF/'judge.json')
    assert actual==read(REF/'author.json')
    controls=read(REF/'receipts/files/all.json')
    fixed=controls['fixed']
    def review(labels,rec):
        info=score(items,actual,labels)
        for name,value in info.items():assert value==rec[name],name
        for k,cond in [('gained',lambda a,b,y:a==y!=b),('lost',lambda a,b,y:b==y!=a),
                       ('false_approval',lambda a,b,y:a[0]=='1' and y[0]=='0'),
                       ('missed_disclosure',lambda a,b,y:a[2]=='0' and y[2]=='1')]:
            assert sorted(rec[k])==sorted(i for i,y in actual.items() if cond(labels[i],fixed[i],y))
        return info
    for method,pred in controls.items():
        review(pred,report['ordinary'][method])
    for name,result in table.items():
        size=0
        for j,c in enumerate(CHECKS):
            methods={'adaptive':NAMES[:5],'ordinary':NAMES[:3],'first':NAMES[5:]}.get(name,[name])
            cand=choice[c]['candidates']
            best=min(methods,key=lambda k:(cand[k]['loss'],cand[k]['bytes'],NAMES.index(k)))
            if name not in NAMES:assert choice[c][name]==best
            assert result['variants'][j]==best and result['ids'][j]==cand[best]['sha256']
            raw=(files/best/(c+'.sgr')).read_bytes()
            assert sha256(raw).hexdigest()==result['ids'][j] and len(raw)==cand[best]['bytes']
            size+=len(raw)
        assert size==result['bytes']==report['bytes'][name]
        labels={item['id']:''.join(str(int(x>0)) for x in row)
                for item,row in zip(items,result['outputs'],strict=True)}
        assert labels==result['answers']
        for j,v in enumerate(result['variants']):
            assert all(vv[j]==rr[j] for vv,rr in zip(table[v]['outputs'],result['outputs'],strict=True))
        r=review(labels,report['results'][name])
        print(name,r['case_exact'],r['group_exact'],sum(r['per_check_correct'].values()),size)
    for name in ('odds','terminal','ordinary','early_terminal','concat'):
        assert report['ordinary']['new_'+name]==report['results'][name]
    best=max(v['case_exact'] for v in report['ordinary'].values())
    assert report['best']==best==56
    assert report['results']['adaptive']['case_exact']==57<best+7 and not report['advance']
    assert table['keep']['answers']==fixed
    runtime=read(panel/'runtime.json')
    assert runtime['tests']==report['check_count']==2560
    assert runtime['transitions']==report['transitions']==2048
    assert runtime['worst']==report['worst']<1e-8


if __name__=='__main__':
    if not __debug__:raise SystemExit('Checks required')
    replay()
