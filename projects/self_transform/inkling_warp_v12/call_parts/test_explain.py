"""Check every error category with constructed records and the earlier outside arm."""
from copy import deepcopy
from explain import need,pattern,rows,summary,ERRORS,OUTSIDE,SRC,HERE,load,digest


def test():
    p=dict(ended=True,valid=True,action=True,expected=[('one','x'),('two','y')],
           observed=[('one','x'),('two','y')])
    seen=set()
    for m in range(8):
        v=deepcopy(p)
        if m&1:v['action']=False
        if m&2:v['observed'][0]=('two','x')
        if m&4:v['observed'][1]=('two','x')
        seen.add(pattern(v))
    seen.add(pattern(dict(p,valid=False)))
    seen.add(pattern(dict(p,ended=False,valid=False)))
    need(seen=={'ok',*ERRORS},'categories')
    need(pattern(dict(p,observed=p['observed'][:1]))=='fields+values','length')
    data=load(SRC/'outside'/(OUTSIDE+'-score.json'))['results']
    meta={r['case']:r for r in load(SRC/'slot-layout.json')['cases']['dev']}
    copies={k:data for k in ('r4','r32',OUTSIDE)}
    prior=set(load(HERE/'values.json')['hashes'])
    q=summary(rows(copies,prior,meta),copies)
    need(q['paired']['new']['n']==101 and q['paired']['seen']['n']==27,'novelty')
    need(q['paired']['all']['both']==38 and q['paired']['all']['neither']==90,'control totals')
    changed=deepcopy(data)
    case=next(k for k,v in changed.items() if v['exact'])
    a=changed[case]
    a['observed'][0][1]=digest('synthetic word')
    a['arguments']=a['exact']=False
    copies['r4']=changed
    record=rows(copies,prior,meta)
    q=summary(record,copies)
    need(q['paired']['all']['net']==q['paired']['all']['gained']['values']==1,'one value')
    a['exact']=True
    try:rows(copies,prior,meta)
    except ValueError:return
    raise AssertionError('inconsistent grade')


if __name__=='__main__':
    test()
    print('All joint errors, 101 distinct-value requests, corrupted grade and one fabricated reversal checked.')
