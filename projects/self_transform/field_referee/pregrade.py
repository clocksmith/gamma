"""Validate both forks as a unit before either scorer opens any answer key."""
import json
from pathlib import Path
from types import SimpleNamespace
import sys

from audit import verify
import gates
from history import plan
from inputs import canonical, sha
import score
import second


def main(arguments,token,desks,raw,payload,transfer,picks,extra,*ranges):
    if not __debug__:
        raise ValueError("Python assertions required")
    meta=[verify(r,payload,transfer) for r in ranges]
    score.check(meta and meta[0]["start"]==0 and meta[-1]["end"]==64,"full sample")
    score.check(all(x["end"]==y["start"] for x,y in zip(meta,meta[1:])),"out of order")
    data=raw.read_bytes()
    score.check(data==b"".join((r/"events.jsonl").read_bytes() for r in ranges),"trace order")
    events=list(map(json.loads,data.splitlines()))
    expected=gates.gates(events)
    expected["source"]=sha(data)
    score.check(canonical(expected)==picks.read_bytes(),"unguided selection digest")
    score.check(canonical(plan(desks,token,raw))==extra.read_bytes(),"extra rule digest")
    options=SimpleNamespace(directory=arguments,tokenizer=token,desks=desks)
    d,repair=score.contract(score.V15)
    tok,roles,cases,book=score.prepare(options,d,repair)
    args=(data,d.key,tok,roles,cases,repair,book)
    a=score.predictions(*args)
    b=second.predictions(*args)
    score.check(a.keys()==b.keys(),"different cases")
    for i,row in a.items():
        right=b[i]
        score.check(row[0]==right[0],"action")
        for j in (3,4):
            score.check(row[j][row[1]]==right[j][right[1]],"changed baseline")
    print("Verified",len(a),"requests,",
          sum(p["first"]+p["second"] for p in meta),"complete branches before grading")
    print("Trace",sha(data),"selections",sha(picks.read_bytes()),"extra",sha(extra.read_bytes()))


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
