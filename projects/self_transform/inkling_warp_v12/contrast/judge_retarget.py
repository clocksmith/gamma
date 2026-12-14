"""Obtain a centered trial decision against both versions of the trained controls."""
import sys,json
from pathlib import Path
from audit_trial import audit,OFF
from judge_service import require,read,judge,key
from judge_center import compare


def measure(folder,assets,old,new):
    root=Path(folder)
    first=judge(old,assets)
    second=judge(new,assets)
    control=compare(old,new,assets)
    need=read(root/'enrollment.json')
    require(need['objective']=='centered/1.5' and need['branch']==key(control),'centered branch')
    for role in second['admitted']:
        require(read(root/(role+'-initial.json'))['target']==
                read(Path(new)/(role+'-initial.json'))['target'],'same objective')
    review=audit(folder,assets,new)
    for group,g in review['groups'].items():
        pairs=[]
        for name,a in g['arms'].items():
            if 'train' not in a:continue
            op,role=name.split('-')
            forward=read(root/(role+'-initial.json'))['target']['forward_s']
            a['train']['reference_s']=forward
            a['train']['charged_with_reference_s']=a['train']['end_to_end_s']+forward
            margin={}
            for v in ('float','byte'):
                margin[v]=a[role]['hit']-max(j['arms'][v+'-'+role][role]['hit'] for j in (first,second))
            a['vs_both_targets']=margin
            if op in OFF and name in g['promoted'] and margin['float']>=0 and margin['byte']>0:pairs.append(name)
        g['passes_both']=pairs
    return review


if __name__=='__main__':
    print(json.dumps(measure(*sys.argv[1:]),indent=1,sort_keys=True,allow_nan=False))
