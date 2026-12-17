"""Exercise the independent scorer and the paired changes without real decisions."""
from contrast import grade,ids,METHODS,CHOICES,results
from random import Random
r=Random(10)
seq=ids()
target={i:r.choice(CHOICES)for i in seq}
data={m:{i:r.choice(CHOICES)for i in seq}for m in METHODS}
data['test_perfect']=target
data['test_copy']=dict(data['alone'])
d=grade(data,dict(list(target.items())[:320]),dict(list(target.items())[320:]))
for phase,keys in [('early',seq[:320]),('later',seq[320:]),('all',seq)]:
    perf=d[phase]['test_perfect']
    assert perf['exact']==len(keys)==perf['A']==perf['B']
    assert d[phase]['test_copy']['change']['all']['pairs_changed']==0
    for m,y in data.items():
        x=d[phase][m]
        pair=[k for k in keys if y[k]==target[k]]
        assert x['exact']==len(pair)==sum(c['exact']for c in x['jobs'].values())
        assert x['differ']['exact']==sum(target[k] in ('01','10') for k in pair)
        assert x['differ']['exact']+x['agree']['exact']==x['exact']
        assert x['A']==sum(y[k][0]==target[k][0]for k in keys)
        assert x['B']==sum(y[k][1]==target[k][1]for k in keys)
        assert x['change']['all']['fixed']==sum(data['alone'][k]!=target[k]for k in pair)
        for k in ('fixed','lost','total','pairs_changed'):
            assert x['change']['all'][k]==sum(x['change'][q][k]for q in ('differ','agree'))
for miss in ('invalid','dropped'):
    c={k:dict(v) for k,v in data.items()}
    if miss=='invalid':c['set'][seq[0]]='x0'
    else:del c['set'][seq[0]]
    try:results(target,c)
    except AssertionError:pass
    else:raise AssertionError(miss)
print('Checked 3 periods, 7 synthetic answers per item, gains, losses, splits and missing decisions')
