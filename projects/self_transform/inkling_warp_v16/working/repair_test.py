"""One changed timing may pass. A changed byte, extra field or corrupt time may not."""
import json
from pathlib import Path
from zipfile import ZipFile
from copy import deepcopy
from shelfaudit import content,check

HERE=Path(__file__).resolve().parent
def recording(p):
    with ZipFile(p) as z:return list(map(json.loads,z.read('events.jsonl').splitlines()))

old=recording(HERE.parent/'resident/direct-practice.zip')
test=recording(HERE/'one-job-practice.zip')
assert len(old)>8
build=test[0]['source']

def run(test,old):
    check.trace(list(content(test)),list(content(old)),build)

def bad(f):
    try:f()
    except AssertionError:return
    raise AssertionError('Unexpected acceptance')

bad(lambda:check.trace(test,old,build))
run(test,old)
def exercise(k,v,accept=False):
    data=deepcopy(test)
    row=next(r for r in data if r['event']=='feedback')
    row['lesson'][k]=v
    if accept:run(data,old)
    else:bad(lambda:run(data,old))

exercise('ms',.001,True)
for k,v in [('ms',float('inf')),('ms',-1),('digest','0'*64),('job','x'),('n',2),('bytes',309),('extra',1)]:
    exercise(k,v)
print('Original failure, timing and seven negative checks passed')
