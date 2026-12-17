"""Price the exploratory fallback itself. Candidate latency still requires both sources."""
from pathlib import Path
from time import perf_counter_ns as now
import json
import platform
import resource
import statistics
import sys
from zipfile import ZipFile

from fallback import digest, order, packed, read, route, SEEN


def time_route(root,rows,proof):
    rule_file=root/'ordinary.py'
    init=now()
    pin=read(root/'receipts/ordinary/timing.json')['sha256']
    assert digest(rule_file.read_bytes())==pin
    sys.path.insert(0,str(root.resolve()))
    import ordinary
    assert Path(ordinary.__file__).resolve()==rule_file.resolve()
    load=now()-init
    queue=root/'receipts/queues/cache.zip'
    assert digest(queue.read_bytes())==SEEN
    with ZipFile(queue) as archive:
        facts=[v['fields'] for v in map(json.loads,archive.read('stream/events.jsonl').splitlines())
               if v['event']=='predicted' and not v['repeat']][320:]
    later=read(rows)[320:]
    assert len(later)==len(facts)==160 and [(x['turn'],x['job'],x['id']) for x in later]==list(order())[320:]
    choices={}
    start=now()
    times=[]
    for fields,case in zip(facts,later,strict=True):
        t=now()
        local=ordinary.predict(case['job'],case['text'])
        choices[case['id']]=route(fields,local,1.5)[0]
        times.append(now()-t)
    elapsed=now()-start
    assert choices==read(proof)['later_guesses']
    import fallback
    src=rule_file.stat().st_size
    return dict(system=platform.system(),machine=platform.machine(),python=platform.python_version(),
        fallback_sha=digest(Path(fallback.__file__).read_bytes()),code=pin,code_bytes=src,
        setup_ns=load,total_ns=elapsed,individual_ns=times,median_ns=statistics.median(times),
        p95_ns=sorted(times)[151],source_RSS_native=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        outcome=digest(packed(choices)))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    r=time_route(*map(Path,sys.argv[1:4]))
    with Path(sys.argv[4]).open('xb') as f:f.write(packed(r))
    print({k:v for k,v in r.items() if k!='individual_ns'})
