"""Identity diagnostic plus integer boundaries for the live-history comparison."""
from pathlib import Path
from unittest.mock import patch
import sys
import contrast as c

def run(full,key):
    m,v,f=c.archived(full)
    m['kept']={j:16 for _,j,k in c.order()}
    for k,b in zip(('feedback_exact','adjusted_feedback_exact'),v.values(),strict=True):
        m[k]=sum(b[t]==y for t,y in f.items())
    with patch.object(c,'archived',return_value=(m,v,f)):
        d=c.report(full,full,key)
        assert all(e['tests']==dict(memory=False,training=True,later=True,all=True)
                   and not e['passed'] for e in d['answers'].values())
        assert d['retained_buffer_bytes_saved']==0
    old=dict(memory=8)
    new=dict(memory=6,maximum_learning_ms=60000)
    reference=dict(later=1,all=2)
    assert all(c.criterion(old,new,reference,reference).values())
    for name,change in [('memory',dict(memory=7)),('training',dict(maximum_learning_ms=60000.01)),
                        ('later',dict(later=0)),('all',dict(all=1))]:
        bad=c.criterion(old,new|change,reference,reference|change)
        assert [k for k,v in bad.items() if not v]==[name]
    print('Identity, equality and four failing thresholds checked')

if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    run(Path(sys.argv[1]),Path(sys.argv[2]))
