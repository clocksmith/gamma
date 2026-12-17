"""Size one live job on the original order. No time estimate is a physical measurement."""
from pathlib import Path
import sys
from zipfile import ZipFile
import json

TOKEN_BYTES=196608
CONV=3833856


def forecast(path):
    with ZipFile(path) as z:
        src=json.loads(z.read('audit.json'))
        rows=list(map(json.loads,z.read('events.jsonl').splitlines()))
    anchors=next(e for e in rows if e['event']=='root')
    share=next(e for e in rows if e['event']=='role')
    start=anchors['n']+share['n']
    common=anchors['bytes']+TOKEN_BYTES*share['n']+CONV
    active={}
    writes=reads=peak=record=0
    requests=[e for e in rows if e['event']=='predicted']
    feedback=[e for e in rows if e['event']=='feedback']
    assert len(requests)==500
    for x,f in zip(requests,feedback,strict=True):
        j=x['job']
        before=active.get(j,0)
        assert x['prefixSize']==start+before
        if before:reads+=TOKEN_BYTES*before+CONV
        if f['stored']:
            after=before+x['spans'][0]['n']+f['stored']['n']
            active[j]=after
            writes+=(after-before)*TOKEN_BYTES+CONV
            record=max(record,(after-before)*TOKEN_BYTES+CONV)
            peak=max(peak,common+TOKEN_BYTES*after+CONV*3)
            assert f['host']==common+sum(q*TOKEN_BYTES+CONV for q in active.values())
    assert sum(active.values())==13289
    assert common+sum(q*TOKEN_BYTES+CONV for q in active.values())==src['after_learning']['image']
    return dict(tokens=sum(active.values()),max_job=max(active.values()),common_image=common,
        maximum_active_images=peak,largest_write=record,total_write=writes,
        total_read=reads,archive=TOKEN_BYTES*sum(active.values())+CONV*len(active),
        worker_limit=src['after_learning']['bufferBytes']//4)

if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    print(forecast(Path(sys.argv[1])))
