"""Match two verified physical histories before comparing their recorded costs."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import json
import sys

HERE=Path(__file__).resolve().parent
BANK=15_670_444_032


def records(filename):
    with ZipFile(filename) as h:
        body=h.read('events.jsonl')
        assert sha256(body).hexdigest()+'  events.jsonl' in h.read('checks.sha256').decode().splitlines()
        rows=list(map(json.loads,body.splitlines()))
        report=json.loads(h.read('audit.json'))
    assert rows[0]['backend']=='amd'
    assert report['attempts']==report['matched']['predicted']==500
    loaded=next(r for r in rows if r['event']=='loaded')
    assert loaded['resident']+loaded['staged']==BANK
    assert all(e['digest']==loaded['bank'] for e in rows if e['event']=='audit')
    return rows,report


def check(left,right):
    def rows(seq,k):return [e for e in seq if e['event']==k]
    matched={}
    identities=dict(setup='model bankID input description',loaded='bank',root='history routes n',
        role='history routes n',recall='phase report',predicted='i repeat digest job fields tag routes prefix visits',
        feedback='i repeat label changed library host',checkpoint='history',catalog='digest bytes',
        reimport='history routes n count ticket',restored='history count',closed='attempts opens closes')
    for kind,fields in identities.items():
        a=rows(left,kind)
        assert len(a)>0
        for i,(l,r) in enumerate(zip(a,rows(right,kind),strict=True)):
            for key in fields.split():assert l[key]==r[key],(kind,i,key)
            if kind=='predicted':
                for key in ['prediction','base','scores','steps','bytes','checksums']:
                    assert l['proposed']['small'][key]==r['proposed']['small'][key],(kind,i,key)
            elif kind=='feedback':
                assert l['results']['small']['after']==r['results']['small']['after']
                for branch,keys in [('stored','signature routes n next prior'),('lesson','job n digest bytes')]:
                    x=l[branch];y=r[branch]
                    if i<320:
                        for key in keys.split():assert x[key]==y[key],(branch,i,key)
                    else:assert x is y is None
        matched[kind]=len(a)
    assert matched['predicted']==matched['feedback']==500 and matched['recall']==3
    return matched


def summary(rows,audit):
    traffic=[r['stored'] if r.get('stored') else r for r in rows if r.get('stored') or 'visits' in r]
    assert len(traffic)==823
    return dict(worker_ms=audit['elapsed'],sampled_peak_rss=audit['rss'],tracked_peak_gpu=audit['peak_device'],
        least_available=min(r['avail'] for r in rows if 'avail' in r),
        least_gtt=min(r['gtt'] for r in rows if 'gtt' in r),visits=sum(r['visits'] for r in traffic),
        uploads=sum(r['upload'] for r in traffic),peak_worker=audit['peak_worker'],
        host_experts=next(e for e in rows if e['event']=='loaded')['staged'])


def main(target):
    if not __debug__:raise RuntimeError('enable assertions')
    a,prior=records(HERE.parent/'branch/amd-history.zip')
    b,new=records(HERE/'direct-history.zip')
    count=check(a,b)
    x=summary(a,prior);y=summary(b,new)
    assert x['visits']==y['visits'] and x['uploads']>0 and y['uploads']==y['host_experts']==0
    assert x['host_experts']*2==BANK and x['host_experts']+x['tracked_peak_gpu']>=y['tracked_peak_gpu']
    print(count,x,y)
    out=dict(staged=x,direct=y,match=count)
    with target.open('x') as f:f.write(json.dumps(out,indent=2,sort_keys=True)+'\n')


if __name__=='__main__':main(Path(sys.argv[1]))
