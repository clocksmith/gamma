"""Check the guarded worker's physical and protocol invariants without reading the judge."""
from pathlib import Path
from collections import Counter
import json
import math
import re
import sys

from inputs import sha, canonical, key
from build import PAYLOAD
from score import check

BANK = "28a1a13c77b11535812f1cc952ece5912b21858bc8d218121d6a86bd3b9a2673"
MODEL = "ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17"
BANK_BYTES = 15670444032


def fingerprint(s):
    check(isinstance(s,str) and re.fullmatch("[a-f0-9]{64}",s), "missing digest")
    return s


def only(rows, kind):
    matches = [r for r in rows if r["event"]==kind]
    check(len(matches)==1, "expected exactly one " + kind)
    return matches[0]


def observe(rows, q, index):
    before, full, opt = (only(rows,k) for k in ("base","panel","optional"))
    check(all(x["case"]==q["case"] and x["index"]==index for x in rows), "case order")
    base = before["ids"]
    check(base==full["base"]==opt["base"],"disagreement on original")
    cut = base.index(91)+1
    check(key(q["ids"]+base[:cut])==before["root"],"incorrect root")
    check(full["signature"]==before["before"],"root mismatch")
    check(before["visits"]==48*(len(q["ids"])+len(base)) and before["upload"]==0,"wrong route counts")
    check(base[-1]==200010 and 0<len(base)<=48,"bad termination")
    check(0<before["baseMs"]<=full["ms"] and 0<opt["ms"]<full["ms"],"bad clock")
    check(full["baseRole"]==before["baseRole"],"role mismatch")
    check(opt["prefix"]==base[:len(opt["prefix"])],"optional prefix")
    for k in ("signature","before","liveDigest","routes"):
        fingerprint(before[k])
    errs=[]
    for obs,r in ((before,full),(opt,opt)):
        sig=obs["signals"]
        for k in ("js","mass","maxErr"):
            check(math.isfinite(sig[k]),"nonfinite signal")
        check(-1e-10<=sig["js"]<=math.log(3)+1e-10,"invalid divergence")
        check(0<=sig["mass"]<=1+1e-8,"invalid mass")
        check(sig["n"]==(33 if obs is before else min(2,len(r["branches"]))),"counted shared prefixes twice")
        check(sig["margin"] is None if sig["n"]==1 else sig["margin"]>=0,"invalid margin")
        fingerprint(sig["state"])
        fingerprint(r["signature"])
        check(r["parity"] is True,"replay failed")
        options = [row["role"] for row in r["branches"]]
        check(len(options)==len(set(options)) and r["baseRole"] in options,"bad set")
        check(set(options)==set(range(38)) if obs is before else 38 in options,"bad choices")
        for branch in r["branches"]:
            for k in ("after","steps","routes"):
                fingerprint(branch[k])
            check(0<=branch["restoreMs"]<=branch["ms"],"branch clock")
            check(math.isfinite(branch["logp"]) and branch["logp"]<=0,"bad logp")
            if branch["role"]==r["baseRole"]:
                check(branch["ids"]==base and branch["after"]==full["after"],"restored original")
        total=sum(math.exp(br["logp"]) for br in r["branches"])
        check(total<=sig["mass"]+1e-6,"span mass exceeds first-token union")
        errs.append(sig["maxErr"])
    return max(errs)


def verify(folder, inputs, transfer, practice=False):
    raw=inputs.read_bytes()
    check(sha(raw)==PAYLOAD[practice],"input hash")
    data=json.loads(raw)
    check(data["practice"]==practice,"fixture mix")
    pins={line.split("  ")[1]:line.split("  ")[0] for line in transfer.read_text().splitlines()}
    check(pins["inputs.json"]==sha(raw),"transfer mismatch")
    body=(folder/"events.jsonl").read_bytes()
    events=list(map(json.loads,body.splitlines()))
    check((folder/"health").read_bytes()==b"ok\n","guard")
    check(folder.with_suffix(".rc").read_bytes()==b"0\n","exit")
    guard=folder.with_suffix(".log").read_text()
    check("release free" in guard and "rc: 0, reason: null" in guard,"lease or guard")
    monitor=list(map(json.loads,(folder/"monitor.jsonl").read_text().splitlines()))
    check(monitor and min(r["min"] for r in monitor)>32*2**30,"memory floor")
    check(max(r["peak"] for r in monitor)>0,"no GPU activity")
    labels=Counter(r["event"] for r in events)
    check(set(labels)<={"setup","loaded","audit","pipeline","range","base","branches","panel","optional","complete"},"bad events")
    check(events[0]["event"]=="setup" and events[-1]["event"]=="complete","run boundary")
    start=only(events,"setup")
    check(start["backend"]=="amd" and "radv" in start["description"] and start["streamed"] is False,"backend")
    check(start["model"]==MODEL and start["input"]==sha(raw) and start["source"]==pins["worker/doppler/closure.sha256"],"worker hash")
    loaded=only(events,"loaded")
    check(loaded["bank"]==BANK and loaded["resident"]==BANK_BYTES and loaded["staged"]==0,"bank")
    checks=[x for x in events if x["event"]=="audit"]
    check([x["phase"] for x in checks]==["before","after"],"audit order")
    check(all(r["digest"]==BANK and r["bytes"]==BANK_BYTES for r in checks),"bank integrity")
    span=only(events,"range")
    a,b=span["a"],span["b"]
    check(0<=a<b<=len(data["items"]) and span["practice"]==practice,"range")
    check([x["index"] for x in events if x["event"]=="panel"]==list(range(a,b)),"order")
    check(all(a<=x["index"]<b for x in events if "index" in x),"extra rows")
    err=max(observe([r for r in events if r.get("index")==i],data["items"][i],i) for i in range(a,b))
    done=only(events,"complete")
    check(done["peak"]<=start["limit"] and min(x["gtt"] for x in events if "gtt" in x)>12*2**30,"device floor")
    return dict(events=sha(body),monitor=sha((folder/"monitor.jsonl").read_bytes()),transfer=sha(transfer.read_bytes()),
                start=a,end=b,cases=b-a,elapsed_ms=done["elapsed"],max_error=err,active_peak=done["peak"],
                peer_ns=sum(x["peerNs"] for x in events if x["event"]=="panel"),
                gpu_busy_peak=max(x["peak"] for x in monitor),bank=loaded["bank"],
                first=sum(len(x["branches"]) for x in events if x["event"]=="panel"),
                second=sum(len(x["branches"]) for x in events if x["event"]=="optional"))


if __name__=="__main__":
    print(json.dumps(verify(*map(Path,sys.argv[1:4]),practice="--practice" in sys.argv[4:]),sort_keys=True))
