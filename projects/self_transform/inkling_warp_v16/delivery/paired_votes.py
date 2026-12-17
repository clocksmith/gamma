"""Locate differences rather than treating the net count as hardware agreement."""
from pathlib import Path
import sys
from compare import load, compare

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from chronology import order,digest,packed
from score import read
from paired import compare as outcome


def inspect(src,dst,truth):
    assert digest(truth.read_bytes())=='1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779'
    key=read(truth)
    ref=compare(src,dst)
    a,ma,x=load(src)
    b,mb,y=load(dst)
    assert x!=y and not mb['practice']
    before=[e for e in a if e['event']=='predicted' and not e['repeat']][320:]
    after=[e for e in b if e['event']=='answer' and not e['repeat']]
    assert len(key)==len(after)==len(before)==160
    votes={name:{} for name in ('source','source_fixed','dest','dest_fixed')}
    rows=[]
    def point(e,v):
        return dict(base=v['base'],corrected=v['prediction'],margins=v['scores'],
            gaps=[q['scores'][1]-q['scores'][0] for q in e['fields']])
    for i,((turn,j,k),p,q) in enumerate(zip(order()[320:],before,after,strict=True)):
        assert p['job']==q['job']==j and turn>=16 and p['i']==i+320 and q['i']==i
        u=point(p,p['proposed']['small'])
        v=point(q,q['vote'])
        for name,item in [('source',u),('dest',v)]:
            votes[name][k]=item['base']
            votes[name+'_fixed'][k]=item['corrected']
            for col,val in [('base','gaps'),('corrected','margins')]:
                assert ''.join(str(int(h>0)) for h in item[val])==item[col]
        if u['base']!=v['base'] or u['corrected']!=v['corrected']:
            rows.append(dict(index=i,job=j,item=k,expected=key[k],source=u,destination=v,
                             second_same_prefix=u['base'][0]==v['base'][0]))
    assert [x['index'] for x in rows]==[x['i'] for x in ref['changes']]
    counts={k:sum(a[t]==b for t,b in key.items()) for k,a in votes.items()}
    assert [counts[k] for k in votes]==[ma['scores'][n]['joint'] for n in ['cache','small']]+[
        mb['scores'][n]['joint'] for n in ['examples','adjusted']]
    comparisons={s+' to '+t:outcome(votes[s],votes[t],key)
                 for s,t in [('source','dest'),('source_fixed','dest_fixed'),
                             ('source','source_fixed'),('dest','dest_fixed')]}
    return dict(hashes=[x,y],correct=counts,changes=rows,paired=comparisons)


if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    r=inspect(*map(Path,sys.argv[1:4]))
    with Path(sys.argv[4]).open('xb') as out:out.write(packed(r))
    for k,d in r['paired'].items():print(k,d['gained'],d['lost'],d['same'])
