"""Recompute the open screening decision using public, deidentified branch-level observations."""
import json
import math
from pathlib import Path
import sys

from gates import ARMS, FORKS, BUDGET, METHODS, evaluate, priority
from score import check
from history import recount as lookup_control
from inputs import key
from diagnose import summarize


def matched(row, fork):
    n = 38 + (fork=="second")
    s = row[fork]
    scores = s["scores"]
    base = s["base"]
    check(isinstance(scores, list) and len(scores)==n,"shape")
    legal = [j for j,x in enumerate(scores) if x is not None]
    check(legal and base in legal,"missing baseline")
    check(fork!="first" or len(legal)==38,"truncated choices")
    check(fork!="second" or 38 in legal,"missing close")
    check(all(isinstance(scores[j], (float,int)) and math.isfinite(scores[j]) and
              scores[j]<=0 for j in legal),"span scores")
    check(sum(math.exp(scores[j]) for j in legal)<=s["mass"]+1e-6,"probability mass")
    order = sorted(legal, key=lambda j:(-scores[j],j))
    out = {"top2":order[:2], "base_role":base,"legal":legal}
    for mode in ARMS:
        indices=s[mode]
        check(indices==sorted(set(indices)) and set(indices)<=set(legal),"invalid branch")
        accurate=set(indices)
        correct=int(base in accurate)
        def count(choices):
            return dict(rescue=int(not correct and any(j in accurate for j in choices)),
                        spoil=int(correct and any(j not in accurate for j in choices)),
                        oracle=int(correct or any(j in accurate for j in choices)))
        out[mode]=dict(base=correct,branches=[int(j in accurate) for j in range(n)],
                       full=count(legal),top2=count(order[:2]))
    return out


def recount(data):
    rows=data["rows"]
    check(len(rows)==64 and len({s["id"] for s in rows})==len(rows),"case set")
    check(all(len(x["id"])==64 for x in rows),"case hashes")
    total=0
    for audit in data["device"]:
        check(audit["start"]==total and audit["end"]>total,"ranges")
        total=audit["end"]
    check(total==64,"incomplete ranges")
    # Reconstruct the selections from the anonymized IDs. This path also
    # checks that SHA-256 IDs were not accidentally hashed twice.
    scores={k:{r["id"]:matched(r,k) for r in rows} for k in FORKS}
    for k in FORKS:
        check(sum(len(x["legal"]) for x in scores[k].values())==sum(x[k] for x in data["device"]),"branch count")
    picks={}
    use_loop=max(row[k]["maxErr"] for row in rows for k in FORKS)<=.10
    by_fork={k:priority(k,{r['id']:r[k] for r in rows},use_loop) for k in FORKS}
    for mode in METHODS:
        if not use_loop and mode in {"loop","combined"}:
            continue
        for where in [*FORKS]+(["mixed"] if mode in {"confidence","combined"} else []):
            available=[]
            for r in rows:
                i=r["id"]
                scores_here={k:by_fork[k][i][mode] for k in FORKS if where in {k,"mixed"} and i in by_fork[k]}
                if scores_here:
                    k=max(scores_here,key=scores_here.get)
                    available.append((scores_here[k],[i,k]))
            ordered=sorted(available,key=lambda v:v[0],reverse=True)
            picks[where+"-"+mode]=[v[1] for v in ordered[:BUDGET]]
    check(key(picks)==data["selection_digest"],"changed referrals")
    # Admission records form an ordered list, unlike the canonicalized plan map.
    picks={k+"-"+m:picks[k+"-"+m] for k in (*FORKS,"mixed") for m in METHODS if k+"-"+m in picks}
    report=evaluate(picks,scores)
    check(key(report)==data["decision_digest"],"changed decision")
    coverage={}
    for fork in FORKS:
        items=list(scores[fork].values())
        cover={}
        for flag in ("gold_full","gold_top2"):
            bits=[r[fork][flag] for r in rows]
            check(set(bits)<={0,1},"coverage")
            cover[flag]=sum(bits)
        check(cover["gold_top2"]<=cover["gold_full"],"coverage order")
        cover["branches"]=sum(len(x["legal"]) for x in items)
        cover["opportunities"]=sum(len(x["legal"])>1 for x in items)
        for a in ARMS:
            cover[a]=dict(
                first_by_score=sum(x[a]["branches"][x["top2"][0]] for x in items),
                full=sum(x[a]["full"]["rescue"] for x in items),
                top2=sum(x[a]["top2"]["rescue"] for x in items),
                at_risk=sum(x[a]["full"]["spoil"] for x in items))
        coverage[fork]=cover
    if "extra" in data:
        check(data["extra"]["source"]==data["source"],"profile sources")
        check(lookup_control(data["extra"]["picks"],scores)==data["profiles"],"profile mismatch")
    if "diagnosis" in data:
        check(summarize(data)==data["diagnosis"],"diagnostic summary")
        for k,part in data["diagnosis"]["by_changed_decision"].items():
            check(part["full_rescues"]==coverage[k]["direct"]["full"] and
                  part["top2_rescues"]==coverage[k]["direct"]["top2"],"name versus continuation")
    return report,coverage,scores,picks


def show(data):
    report,coverage,_,_=recount(data)
    print("Recounted 64 open development items")
    print("Base",report["base"],"minimum",report["min_total"],"larger peer eligible",report["proceed"])
    print("Action correct",sum(x["action"] for x in data["rows"]))
    for k in FORKS:
        print(k,coverage[k])
    print("Any fork, one change",report["available"])
    if "profiles" in data:
        print("Additional controls",data["profiles"])
    print("Gate | raw maximum | repaired maximum | raw rescues | repaired rescues")
    for k,p in report["gated"].items():
        print(k,*(p[m][q] for q in ("ceiling","full") for m in ARMS),sep=" | ")


if __name__=="__main__":
    show(json.loads(Path(sys.argv[1]).read_bytes()))
