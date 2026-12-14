"""Mutate a digest-consistent fake stream. No model strings, targets or fitting."""
from pathlib import Path
from collections import defaultdict
from tempfile import TemporaryDirectory
import judge_grid as g


def test(folder):
    layout=g.read(g.grade.HERE/'requests.json')
    jobs=[j for j in layout['jobs'] if j['prompt']=='base']
    out=defaultdict(dict)
    trace=[]
    for j in jobs:
        f=layout['schedule'][j['task']]['base'][j['group']]
        tag=j['task']+'-'+j['arm']
        batch={key:[g.grade.END] for key in f['keys']}
        out[tag].update(batch)
        trace.append(dict(job=j,work=dict(inputs=f['stored'],output_ids=g.pin(batch),keys=f['keys'])))
    def put(file,value):(folder/file).write_bytes(g.pack(value))
    meta={}
    for name,items in out.items():
        put(name+'.private',items)
        meta[name]=dict(count=len(items),tokens=len(items),sha=g.pin(items))
    put('opening.json',dict(scope=dict(full='dummy')))
    put('outputs.json',meta)
    put('closing.json',dict(stamp=dict(full='dummy'),outputs=g.pin(meta),inputs=g.pin(jobs)))
    put('work.json',trace)
    g.need(g.inputs(folder,layout)==out,'valid fake stream')
    def reject():
        try:g.inputs(folder,layout)
        except ValueError:return
        raise RuntimeError('accepted')
    record=trace[-1]['work']
    expected=record['output_ids']
    record['output_ids']='0'*64
    put('work.json',trace)
    reject()
    record['output_ids']=expected
    put('work.json',trace)
    name='T-index'
    path=folder/(name+'.private')
    path.write_bytes(g.pack(out[name])+b'\n')
    reject()
    out[name].pop(next(iter(out[name])))
    put(name+'.private',out[name])
    reject()
    print('All 1,160 synthetic sequences accounted for. Bad digest, noncanonical bytes and dropped response rejected.')


if __name__=='__main__':
    with TemporaryDirectory() as d:test(Path(d))
