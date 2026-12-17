"""Use artificial labels and the small worker trial. Never read an evaluation key."""
from pathlib import Path
import sys
from collect import collect,recording,METHODS,CHOICES
from fallback import apply
from grade import paired,compare,opportunities,counts


def exercise():
    hybrid=dict(mode='together',prediction='10',views=[dict(fields=[
        {'chosen':'1','scores':[0,1.5]},{'chosen':'0','scores':[3,2]}])])
    assert apply(hybrid,'01')==('11',[False,True])
    for i,s in enumerate(CHOICES):
        y=dict(mode='set',prediction=s,views=[dict(fields=[
               {'chosen':s,'scores':[int(k==i)*2 for k in range(4)]}])])
        assert apply(y,'00')==(s,[False,False])
        y['views'][0]['fields'][0]['scores']=[int(k==i)*1.499 for k in range(4)]
        assert apply(y,'00')==('00',[True,True])
    truth={'p01-01':'00','p01-02':'01','p02-01':'10','p02-02':'11'}
    left=dict(zip(truth,['00','01','?0','??']))
    right=dict(zip(truth,['01','00','10','11']))
    base=counts(truth,left)
    assert base['exact']==2 and base['invalid']==2 and base['A']==2 and base['B']==3
    effect=paired(truth,left,right)
    assert effect['all']['items']==[2,0,2] and effect['all']['without_one']==[-2,2]
    assert effect['differ']['items']==[1,0,1]
    data={k:left if k=='alone' else right for k in METHODS}
    for mode in METHODS:
        if mode!='together':data[mode+'-extra']=right
    assert compare(truth,data)['set']['against_separate']['all']['margin']==0
    assert opportunities(truth,data)['raw']['best_pair']==4
    print('checked cutoff, malformed fields, ties, conflicts, job counts and hindsight ceilings')


def toy(home,book,training):
    trial=collect(home,book,training,None,True)
    assert len(trial['stream'])==44 and len(trial['later'])==5
    for name in METHODS:
        r,_,_=recording(home/('practice-'+name+'.zip'),name,True)
        for q in r:
            assert apply(q,q['prediction'])[0]==q['prediction']
    assert sum(a.get('role_checks',0)for a in trial['ledger'].values())==120
    print('five toy recordings and all 39 replays agree')


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    exercise()
    if len(sys.argv)>1:toy(*map(Path,sys.argv[1:]))
