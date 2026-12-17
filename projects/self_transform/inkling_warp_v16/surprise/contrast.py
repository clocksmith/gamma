"""Recount both stages without looking up the true answer until after a recorded vote."""
from pathlib import Path
from zipfile import ZipFile
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from chronology import digest, order, packed
from score import read, score
from paired import compare

KEY='1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779'


def archived(path):
    with ZipFile(path) as z:
        assert z.read('status').strip()==b'0' and z.read('health').strip()==b'ok'
        buf=z.read('events.jsonl')
        assert digest(buf)+'  events.jsonl' in z.read('checks.sha256').decode().splitlines()
        meta=json.loads(z.read('audit.json'))
    events=list(map(json.loads,buf.splitlines()))
    assert events[-1]['event']=='complete' and meta['attempts']==500 and meta['late']==160
    rows=[e for e in events if e['event']=='predicted' and not e['repeat']]
    feed=[e for e in events if e['event']=='feedback' and not e['repeat']]
    labels={}
    a,b={},{}
    for i,(stamp,x,f) in enumerate(zip(order(),rows,feed,strict=True)):
        turn,j,k=stamp
        assert i==x['i']==f['i'] and x['job']==j
        c=x['proposed']['small']
        a[k]=''.join(q['chosen'] for q in x['fields'])
        b[k]=c['prediction']
        assert a[k]==c['base'] and c['steps']==min(turn,16)
        assert x['at']<=f['at']
        if turn<16:
            assert f['label'] in ('00','01','10','11')
            labels[k]=f['label']
        else:assert f['label'] is None
    assert len(labels)==320 and len(a)==480 and meta['repeated']==20
    return meta,dict(cache=a,small=b),labels


def cost(m):
    return dict(memory=m['after_learning']['bufferBytes'],peak=m['peaks']['bufferBytes'],
                lessons=m['storage']['bytes'],readers=m['corrector_bytes'],
                maximum_learning_ms=max(m['adaptation_subset_ms'].values()),
                first320_ms=sum(m['all_in_per_job_ms'].values()),
                later_ms=m['request']['ms'],complete_ms=m['elapsed'])


def criterion(old,new,a,b):
    return dict(memory=4*new['memory']<=3*old['memory'],training=new['maximum_learning_ms']<=60000,
                later=b['later']>=a['later'],all=b['all']>=a['all'])


def report(before,after,truth):
    assert digest(truth.read_bytes())==KEY
    key=read(truth)
    r,m,f=archived(before)
    s,n,g=archived(after)
    assert r['history']==s['history'] and f==g and not f.keys()&key.keys()
    assert len(key)==160 and set(f)|set(key)==set(m['cache'])
    old,new=cost(r),cost(s)
    results={}
    def evaluate(v,meta,arm):
        d=score(key,{arm:v})['arms'][arm]
        correct=sum(v[k]==y for k,y in f.items())
        assert all(meta['scores'][arm][k]==d[k] for k in ('joint','first','second'))
        return dict(early=correct,later=d['joint'],first=d['first'],second=d['second'],
                    all=correct+d['joint'])
    for arm in ('cache','small'):
        a,b=evaluate(m[arm],r,arm),evaluate(n[arm],s,arm)
        pair=compare(m[arm],n[arm],key)
        assert pair['gain']==b['later']-a['later']
        assert b['early']==s['feedback_exact' if arm=='cache' else 'adjusted_feedback_exact']
        learned_gain=sum(n[arm][k]==y!=m[arm][k] for k,y in f.items())
        learned_loss=sum(m[arm][k]==y!=n[arm][k] for k,y in f.items())
        assert b['early']-a['early']==learned_gain-learned_loss
        criteria=criterion(old,new,a,b)
        results[arm]=dict(before=a,after=b,early_repaired=learned_gain,early_spoiled=learned_loss,
                           later_pair=pair,tests=criteria,passed=all(criteria.values()))
    assert (results['cache']['before']['later'],results['cache']['before']['all'])==(128,371)
    assert (results['small']['before']['later'],results['small']['before']['all'])==(132,373)
    return dict(inputs=[digest(p.read_bytes()) for p in (before,after,truth)],old=old,new=new,
                retained_buffer_bytes_saved=old['memory']-new['memory'],retained=s['kept'],answers=results)


if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    v=report(*map(Path,sys.argv[1:4]))
    with Path(sys.argv[4]).open('xb') as out:out.write(packed(v))
    print(v['old'],v['new'],sum(v['retained'].values()))
    for name,r in v['answers'].items():
        print(name,r['after'],r['tests'],{k:r['later_pair'][k] for k in ('gained','lost','up','down','tied')})
