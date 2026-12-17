"""Compare immutable public transcripts. No labels are used to select a method."""
from collections import Counter
from pathlib import Path
import argparse
import json
import sys
from zipfile import ZipFile

from check import PRIOR,TRUTH,moments
from chronology import digest,order,packed
from score import read


def report(reference,new,truth):
    assert digest(truth.read_bytes())==TRUTH and digest(reference.read_bytes())==PRIOR
    labels=read(truth)
    with ZipFile(reference) as z:
        old=json.loads(z.read('stream/report.json'))
        earlier=list(map(json.loads,z.read('stream/events.jsonl').splitlines()))
    with ZipFile(new) as z:
        trial=json.loads(z.read('audit.json'))
        events=list(map(json.loads,z.read('events.jsonl').splitlines()))
    def take(rows,event):
        return [q for q in rows if q['event']==event]
    calls=take(events,'predicted')
    assert len(calls)==500 and trial['matched']['predicted']==500
    def paid(rows):
        x=take(rows,'settled')
        y=take(rows,'feedback')
        p=take(rows,'predicted')
        assert len(x)==len(y)==len(p)==500
        wall=[t['wall']+f['elapsed'] for t,f in zip(x,y,strict=True)]
        b=[t['at'] for t in x]
        return dict(practice=moments(wall[:320]),test=moments(wall[320:480]),
                    repeat=moments(wall[480:]),settled_span_ms=b[-1]-b[0],
                    with_activity=[i for i,q in enumerate(p) if q['before']!=q['after']],
                    load=moments([q['load'] for q in p[320:480]]))
    cost=paid(events)
    def accuracy():
        jobs={}
        changes=[]
        counts=Counter()
        for (t,j,item),entry in zip(order()[320:],calls[320:480],strict=True):
            assert t>=16 and j==entry['job']
            r=entry['proposed']['small']
            y=labels[item];raw=r['base'];edit=r['prediction']
            z=jobs.setdefault(j,Counter())
            for c in (z,counts):
                c['examples']+=raw==y
                c['examples_corrected']+=edit==y
                c['gained']+=raw!=y and edit==y
                c['lost']+=raw==y and edit!=y
                c['changed']+=raw!=edit
            if raw!=edit:changes.append(dict(job=j,item=item,expected=y,examples=raw,corrected=edit))
        assert counts['examples']==trial['scores']['cache']['joint']
        assert counts['examples_corrected']==trial['scores']['small']['joint']
        return dict(totals=counts,jobs=jobs,changed=changes)
    obs=take(events,'audit')
    reads=sum(e.get('upload',0)+(e.get('stored') or {}).get('upload',0) for e in events)
    staged=take(events,'loaded')[0]
    base=trial['old_at_checkpoint']
    kept=trial['after_learning']['bufferBytes']
    return dict(original=digest(reference.read_bytes()),implementation=digest(new.read_bytes()),
        ordinary=paid(earlier),shared=cost,decision=accuracy(),
        check_ms=[q['ms'] for q in obs],upload=reads,load_bank_ms=staged['elapsed'],
        retained_drop=(base-kept)/base,
        inflight_drop=1-trial['peaks']['bufferBytes']/old['max_snapshot_bytes'],
        peak_rss_drop=1-trial['rss']/old['sampled_rss'],max_update=max(trial['adaptation_subset_ms'].values()),
        all_in=moments(list(trial['all_in_per_job_ms'].values())),
        prior=old,trial=trial)


if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    p=argparse.ArgumentParser()
    for k in ['reference','new','truth','target']:p.add_argument(k,type=Path)
    a=p.parse_args()
    result=report(a.reference,a.new,a.truth)
    with a.target.open('xb') as f:f.write(packed(result))
    print(result['decision']['totals'],result['retained_drop'],result['trial']['buffer_target'])
