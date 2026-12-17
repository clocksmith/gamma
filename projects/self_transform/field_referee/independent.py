"""Standard-library recount of the bound, independent of all study modules.

Given the deidentified branch outcomes, recover the 16-request gates, the
benefit of perfect selection with fallback and the fixed action-rule results.
This does not authenticate a model run or reconstruct original language labels.
"""
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys

FORKS=("first","second")
MODES=("direct","corrected")


def digest(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False,
                                     separators=(",",":")).encode()).hexdigest()


def need(ok):
    if not ok:
        raise ValueError("invalid record or inconsistent recount")


def read(record):
    rows=record["rows"]
    need(len(rows)==64 and len({row["id"] for row in rows})==64)
    allow_loop=max(r[f]["maxErr"] for f in FORKS for r in rows)<=0.10
    mass={}; margin={}; delta={}
    for fork in FORKS:
        eligible=[r[fork] for r in rows if r[fork]["n"]>1]
        mass[fork]=[s["mass"] for s in eligible]
        margin[fork]=[s["margin"] for s in eligible]
        delta[fork]=[s["js"] for s in eligible]

    def rank(v,population):
        return statistics.mean((v>x)+0.5*(v==x) for x in population)

    # Use pairwise fractional wins rather than sorting groups of tied scores.
    def scores(r,f):
        s=r[f]
        if s["n"]==1:
            return {}
        m=rank(-s["margin"],[-v for v in margin[f]])
        q=rank(-s["mass"],[-v for v in mass[f]])
        out={"random":digest(["random-1017",f,r["id"]]),
             "confidence":(m+q)/2,"margin":m,"mass":q}
        if allow_loop:
            js=rank(s["js"],delta[f])
            out.update(loop=js,combined=(m+q+js)/3)
        return out

    priorities={f:[scores(r,f) for r in rows] for f in FORKS}
    keys=list(priorities["first"][0])
    plans={}
    for mode in keys:
        for pos in ("first","second","mixed"):
            if pos=="mixed" and mode not in {"confidence","combined"}:
                continue
            cohort=[]
            for i,r in enumerate(rows):
                choices=[(priorities[f][i][mode],f) for f in FORKS
                         if pos in (f,"mixed") and mode in priorities[f][i]]
                if choices:
                    val,f=max(choices,key=lambda v:v[0])
                    cohort.append((val,[r["id"],f]))
            cohort.sort(key=lambda pair:pair[0],reverse=True)
            plans[pos+"-"+mode]=[y for x,y in cohort[:16]]
    need(digest(plans)==record["selection_digest"])

    byid={row["id"]:row for row in rows}
    base={m:0 for m in MODES}
    for row in rows:
        for f in FORKS:
            p=row[f]
            entries=p["scores"]
            need(len(entries)==38+int(f=="second") and entries[p["base"]] is not None)
            legal=set(i for i,v in enumerate(entries) if v is not None)
            need(len(legal)==38 if f=="first" else 38 in legal)
            need(p["n"]==(33 if f=="first" else min(2,len(legal))))
            need(math.fsum(math.exp(entries[i]) for i in legal)<=p["mass"]+1e-6<=1+1.1e-6)
            for m in MODES:
                need(sorted(set(p[m]))==p[m] and set(p[m])<=legal)
        for m in MODES:
            a,b=[row[f]["base"] in row[f][m] for f in FORKS]
            need(a==b)
            base[m]+=int(a)

    totals={}; good=[]; summary={}
    for name,slots in plans.items():
        out={}
        for mode,orig in base.items():
            full=top2=risk=0
            for i,f in slots:
                obs=byid[i][f]
                okay=set(obs[mode])
                candidates=[(-p,j) for j,p in enumerate(obs["scores"]) if p is not None]
                best={j for p,j in sorted(candidates)[:2]}
                if obs["base"] in okay:
                    risk+=int(len(candidates)>len(okay))
                else:
                    full+=int(bool(okay))
                    top2+=int(bool(okay&best))
            final=orig+full
            out[mode]=dict(full=full,top2=top2,at_risk=risk,n=len(slots),ceiling=final,
                           over_stronger=final-max(base.values()))
            if final>=max(base.values())+4 and "random" not in name:
                good.append([name,mode])
        totals[name]=out
    for mode in MODES:
        a,b=({r["id"] for r in rows if r[f][mode] and r[f]["base"] not in r[f][mode]} for f in FORKS)
        summary[mode]=dict(first=len(a),second=len(b),either=len(a|b),both=len(a&b),
                           perfect_at_budget=base[mode]+min(16,len(a|b)))
    names=["random","margin","mass","confidence","loop","combined"]
    good.sort(key=lambda p:(("first","second","mixed").index(p[0].split("-")[0]),
                            names.index(p[0].split("-")[1]),MODES.index(p[1])))
    packet=dict(base=base,gated=totals,available=summary,proceed=bool(good),
                min_total=max(base.values())+4,qualifying=good)
    need(digest(packet)==record["decision_digest"])
    for name,picks in record.get("extra",{}).get("picks",{}).items():
        options=record["profiles"][name]
        need(set(picks)==set(byid))
        chosen=[(byid[i][f],j,skipped) for i,(f,j,skipped) in picks.items()]
        need(all(o["scores"][j] is not None for o,j,_ in chosen))
        need(options["skipped"]==sum(s for o,j,s in chosen))
        need(options["changed"]==sum(o["base"]!=j for o,j,s in chosen))
        for m in MODES:
            diffs=[int(j in o[m])-int(o["base"] in o[m]) for o,j,s in chosen]
            need(options[m]==dict(exact=base[m]+sum(diffs),rescue=diffs.count(1),spoil=diffs.count(-1)))
    return packet


if __name__=="__main__":
    packet=read(json.loads(Path(sys.argv[1]).read_bytes()))
    print("Recount matched",digest(packet))
    print("Baseline",packet["base"],"required",packet["min_total"],"possible with",packet["qualifying"])
    print("Proceed to comparison with local larger model",packet["proceed"])
