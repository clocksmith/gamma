"""Archived fit only. Run from scratch alongside frozen v10 dependencies."""
from run import initialize, train, encode, read, Paths
import json,time,sys
m=initialize()
for task,rows in train.items():
    t0=time.monotonic()
    p=Paths([encode(task,r['flags'],0) for r in rows])
    ms=p.margins(m,[read(task)])
    print(json.dumps(dict(event='endpoint',task=task,seconds=time.monotonic()-t0,
                          margins={r['id']:float(v) for r,v in zip(rows,ms)}),allow_nan=False),flush=True)
