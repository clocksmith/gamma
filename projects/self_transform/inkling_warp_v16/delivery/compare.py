"""Compare two audited, public transfers without replaying the model or using the labels."""
from hashlib import sha256
from pathlib import Path
from statistics import median
from zipfile import ZipFile
import argparse
import json
import math


def load(path):
    fingerprint=sha256(path.read_bytes()).hexdigest()
    with ZipFile(path) as z:
        assert z.read('health').strip()==b'ok' and z.read('status').strip()==b'0'
        events=z.read('events.jsonl')
        assert (sha256(events).hexdigest()+'  events.jsonl') in z.read('checks.sha256').decode().splitlines()
        return list(map(json.loads,events.splitlines())),json.loads(z.read('audit.json')),fingerprint


def spread(values):
    assert all(math.isfinite(x) and x>=0 for x in values)
    if not values:return {'count':0}
    return {'count':len(values),'median':median(values),'peak':max(values),'mean':math.fsum(values)/len(values)}


def compare(before,after):
    source,am,sa=load(before)
    peer,pm,sb=load(after)
    assert source[0]['model']==peer[0]['model'] and source[0]['bankID']==peer[0]['bankID']
    assert source[0]['backend']=='amd' and peer[0]['backend']=='nvidia'
    is_short=pm['practice']
    jobs,skip,count=(2,4,2) if is_short else (20,320,160)
    assert am['attempts']==skip+count+jobs and pm['attempts']==count+jobs
    original=[e for e in source if e['event']=='predicted' and not e['repeat']][skip:]
    moved=[e for e in peer if e['event']=='answer' and not e['repeat']]
    assert len(original)==len(moved)==count
    assert sum(e['event']=='answer' and e['repeat'] for e in peer)==jobs
    by_job={}
    raw=[];learned=[];other=[];diverged=[]
    mixed=0
    for i,(a,b) in enumerate(zip(original,moved,strict=True)):
        assert a['i']==i+skip and b['i']==i and a['job']==b['job']
        old=a['proposed']['small'];new=b['vote']
        assert old['checksums']==new['checksums'] and old['bytes']==new['bytes']
        j=a['job']
        totals=by_job.setdefault(j,dict(n=0,base=0,corrected=0,route=0,sample=0,logits=0))
        totals['n']+=1
        totals['base']+=int(old['base']==new['base'])
        totals['corrected']+=int(old['prediction']==new['prediction'])
        totals['route']+=int(a['routes']==b['order'])
        totals['sample']+=int(a['tag']==b['tag'])
        if old['base']!=new['base'] or old['prediction']!=new['prediction']:
            diverged.append(dict(i=i,job=j,source=[old['base'],old['prediction']],peer=[new['base'],new['prediction']]))
        for f,(u,v) in enumerate(zip(a['fields'],b['fields'],strict=True)):
            totals['logits']+=int(u['hash']==v['hash'])
            assert u['chosen']==old['base'][f] and v['chosen']==new['base'][f]
            assert u['chosen']==str(int(u['scores'][1]>u['scores'][0]))
            assert v['chosen']==str(int(v['scores'][1]>v['scores'][0]))
            same=(f==0 or old['base'][0]==new['base'][0])
            # Only compare margins conditional on exactly the same output prefix.
            if not same:
                mixed+=1
                continue
            def gap(r):return r['scores'][1]-r['scores'][0]
            raw.append(abs(gap(u)-gap(v)))
            learned.append(abs(old['scores'][f]-new['scores'][f]))
            other.append((abs(old['scores'][f]),int(old['prediction'][f]!=new['prediction'][f])))
    assert len(by_job)==jobs and all(e['n']==count//jobs for e in by_job.values())
    total={k:sum(e[k] for e in by_job.values()) for k in next(iter(by_job.values()))}
    for key in ['base','corrected']:assert pm[key+'_equal']==total[key]
    assert diverged==pm['changes']
    return {'sha256':[sa,sb],'unchanged':total,'jobs':by_job,'raw_gap_change':spread(raw),
            'adjusted_gap_change':spread(learned),'changed_first_prefix_excluded':mixed,
            'crossings_same_prefix':sum(t for m,t in other),
            'changes':diverged,'same_root_bytes':am['history']==pm['history']}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('original',type=Path);p.add_argument('receiver',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args()
    data=compare(a.original,a.receiver)
    encoded=json.dumps(data,sort_keys=True,indent=2,allow_nan=False)+'\n'
    with a.output.open('x') as f:f.write(encoded)
    print({k:v for k,v in data.items() if k not in ('jobs','sha256','changes')})


if __name__=='__main__':main()
