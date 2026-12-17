"""Strip user content and model tokens from verified open results, then recount."""
import json
from pathlib import Path
import sys
from audit import verify
from gates import FORKS, ARMS, gates
from inputs import canonical, sha, key
from replay import recount
from diagnose import tag
from history import recount as lookup_control
from score import check


def make_row(B,F,S,first,second):
    uid=key(B["case"])
    check(uid==key(F["case"])==key(S["case"]),"row keys")
    check(first["action"]==second["action"],"action")
    row=dict(id=uid,action=first["action"],base_ms=B["baseMs"],panel_ms=F["ms"],
             history=B["bytes"],next_history=S["bytes"],live_after=F["after"])
    for fork,scores,scope,signal in (("first",first,F,B),("second",second,S,S)):
        probs=[None]*(38+(fork=="second"))
        for alt in scope["branches"]:
            j=alt["role"]
            check(probs[j] is None,"duplicate")
            probs[j]=alt["logp"]
        metrics={t:signal["signals"][t] for t in ("mass","margin","n","js","maxErr")}
        obs=dict(scores=probs,base=scope["baseRole"],record=key(scope),**metrics)
        check(obs["base"]==scores["base_role"],"base role")
        for m in ARMS:
            obs[m]=[j for j,v in enumerate(scores[m]["branches"]) if v]
        for flag in ("gold_top2","gold_full"):
            obs[flag]=scores[flag]
        row[fork]=obs
    return row


def public(data, inputs, xfer, arguments, tokenizer, folders):
    lab=lambda name: json.loads((data / (name+".json")).read_bytes())
    scores=[lab(k) for k in ("first","next")]
    picks=lab("picks")
    ceilings=lab("ceilings")
    audits=[verify(folder,inputs,xfer) for folder in folders]
    corpus=b"".join((path/"events.jsonl").read_bytes() for path in folders)
    check(sha(corpus)==picks["source"] and all(m["events_sha256"]==sha(corpus) for m in scores),"trace")
    events=list(map(json.loads,corpus.splitlines()))
    check(gates(events)=={k:v for k,v in picks.items() if k!="source"},"gate mismatch")
    by_name=lambda n: [x for x in events if x["event"]==n]
    rows=[]
    for B,F,S in zip(*(by_name(n) for n in ("base","panel","optional")),strict=True):
        uid=key(F["case"])
        rows.append(make_row(B,F,S,*(m["items"][uid] for m in scores)))
    record=dict(scope="open-development",device=audits,source=sha(corpus),
                selection_digest=key(picks["plans"]),decision_digest=key(ceilings),rows=rows)
    results,_,arms,_=recount(record)
    check(results==ceilings,"unequal replay")
    record["extra"]=lab("history")
    record["profiles"]=lookup_control(record["extra"]["picks"],arms)
    record["diagnosis"]=tag(record,corpus,(arguments,tokenizer))
    return record


if __name__=="__main__":
    data,inputs,xfer,arguments,tokenizer,target,*folders=map(Path,sys.argv[1:])
    packet=public(data,inputs,xfer,arguments,tokenizer,folders)
    with target.open("xb") as f:
        f.write(canonical(packet))
    print(target.name,sha(target.read_bytes()))
