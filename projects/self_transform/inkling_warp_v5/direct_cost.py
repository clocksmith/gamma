"""Offline CPU timing diagnostic only. Does not read test labels."""
import hashlib,json,platform,statistics,sys,time
from pathlib import Path

fit=json.loads(Path('inputs.json').read_text())['fit']
inputs=[json.dumps(r['record'],separators=(',',':')) for r in json.loads(Path('prompts.json').read_text())]


def prepare():
    table={}
    for s in fit:
        key=json.loads(s['messages'][1]['content'])['source']
        assert table.setdefault(key,s['label'])==s['label']
    return table


def reply(source,table):
    r=json.loads(source)
    if table[r['source']]=='NO':
        return 'NO'
    start=r['offset']
    return json.dumps('bytes=%d-%d'%(start,start+r['storedBytes']-1))


def batch():
    table=prepare()
    return [reply(s,table) for s in inputs]


def samples():
    a=batch()
    for _ in range(20):
        assert batch()==a
    timings=[]
    for _ in range(31):
        start=time.perf_counter_ns()
        for _ in range(100):
            r=batch()
        timings.append((time.perf_counter_ns()-start)/100000)
        assert a==r
    return dict(version=sys.version,host=platform.machine(),timer='perf_counter_ns',batches_per_block=100,
                median_us=statistics.median(timings),block_mean_us=timings,answers=a,
                source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())


if __name__=='__main__':
    print(json.dumps(samples(),indent=2))
