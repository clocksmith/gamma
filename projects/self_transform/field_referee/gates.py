"""Freeze referral lists using unlabeled physical events only, then bound the benefit."""
from collections import defaultdict
import json
import math
from pathlib import Path
import sys

from inputs import canonical, key, sha


BUDGET = 16
MIN_GAIN = 4
FORKS = ("first", "second")
METHODS = ("random", "margin", "mass", "confidence", "loop", "combined")
ARMS = ("direct", "corrected")


def ranks(pairs):
    """Midrank / n, high when uncertain. Equal observations get equal weights."""
    by_value = defaultdict(list)
    for i, v in pairs:
        assert math.isfinite(v)
        by_value[v].append(i)
    total = sum(map(len, by_value.values()))
    result = {}
    for v in sorted(by_value):
        group = by_value[v]
        val = (len(result) + 0.5 * len(group)) / total
        result.update((i, val) for i in group)
    assert len(result) == total
    return result


def priority(fork, rows, use_loop):
    eligible = {i: row for i, row in rows.items() if row["n"] > 1}
    gap = ranks((i,-s["margin"]) for i,s in eligible.items())
    mass = ranks((i,-s["mass"]) for i,s in eligible.items())
    js = ranks((i,s["js"]) for i,s in eligible.items()) if use_loop else {}
    out = {}
    for i in eligible:
        p = dict(random=key(["random-1017",fork,i]), margin=gap[i], mass=mass[i],
                 confidence=(gap[i]+mass[i])/2)
        if use_loop:
            p.update(loop=js[i],combined=(gap[i]+mass[i]+js[i])/3)
        out[i] = p
    return out


def gates(stream):
    flags = {k:{} for k in FORKS}
    schedule = {}
    for x in stream:
        if x["event"] not in ("base","optional"):
            continue
        ident = key(x["case"])
        k = "first" if x["event"] == "base" else "second"
        assert ident not in flags[k]
        flags[k][ident] = x["signals"]
        assert schedule.setdefault(ident,x["index"]) == x["index"]
    assert flags["first"].keys() == flags["second"].keys()
    assert sorted(schedule.values()) == list(range(64))
    worst = max(s["maxErr"] for rows in flags.values() for s in rows.values())
    use_loop = worst <= .10
    plans = {}
    both = {k:priority(k,rows,use_loop) for k,rows in flags.items()}
    for k in (*FORKS,"mixed"):
        for method in METHODS:
            if k=="mixed" and method not in ("confidence","combined"):
                continue
            if not use_loop and method in ("loop","combined"):
                continue
            rows = []
            for i in schedule:
                available=[j for j in FORKS if i in both[j] and k in (j,"mixed")]
                if available:
                    choice = max(available, key=lambda j:both[j][i][method])
                    rows.append((both[choice][i][method],-schedule[i],i,choice))
            rows.sort(reverse=True)
            plans[k+"-"+method] = [[i,j] for _,_,i,j in rows[:BUDGET]]
    return dict(limit=BUDGET,max_projection_error=worst,loop_usable=use_loop,plans=plans)


def evaluate(plans, grades):
    assert grades["first"].keys()==grades["second"].keys() and len(grades["first"])==64
    for i, row in grades["first"].items():
        assert all(row[a]["base"]==grades["second"][i][a]["base"] for a in ARMS)
    base = {a:sum(r[a]["base"] for r in grades["first"].values()) for a in ARMS}
    strongest = max(base.values())
    summaries, passed = {}, []
    for g,pairs in plans.items():
        assert len(pairs)<=BUDGET and len({i for i,k in pairs})==len(pairs)
        arm_results = {}
        for a in ARMS:
            u = [grades[k][i][a] for i,k in pairs]
            rescue = sum(r["full"]["rescue"] for r in u)
            short = sum(r["top2"]["rescue"] for r in u)
            harm = sum(r["full"]["spoil"] for r in u)
            assert short<=rescue<=len(pairs)
            value = base[a]+rescue
            arm_results[a] = dict(n=len(pairs),full=rescue,top2=short,at_risk=harm,
                                  ceiling=value,over_stronger=value-strongest)
            if not g.endswith("-random") and value>=strongest+MIN_GAIN:
                passed.append([g,a])
        summaries[g]=arm_results
    bound = {}
    for a in ARMS:
        r1,r2 = [{i for i,r in grades[k].items() if r[a]["full"]["rescue"]} for k in FORKS]
        bound[a] = dict(first=len(r1),second=len(r2),both=len(r1&r2),either=len(r1|r2),
                        perfect_at_budget=base[a]+min(BUDGET,len(r1|r2)))
    return dict(base=base, min_total=strongest+MIN_GAIN, available=bound,
                gated=summaries, qualifying=passed, proceed=bool(passed))


def main(events, picks, *args):
    body=events.read_bytes()
    packet=gates(json.loads(x) for x in body.splitlines())
    packet["source"]=sha(body)
    if not args:
        with picks.open("xb") as f:
            f.write(canonical(packet))
        print("Referral list digest",sha(canonical(packet)))
        return
    assert len(args)==3 and picks.read_bytes()==canonical(packet)
    grades={}
    for k,path in zip(FORKS,args[:2]):
        record=json.loads(path.read_bytes())
        assert record["events_sha256"]==packet["source"]
        grades[k]=record["items"]
    result=evaluate(packet["plans"],grades)
    with args[2].open("xb") as f:
        f.write(canonical(result))
    print(json.dumps({k:v for k,v in result.items() if k!="gated"}))


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
