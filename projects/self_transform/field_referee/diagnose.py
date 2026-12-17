"""After scoring, explain the first error of each *uncorrected* open call.

An ordinary name choice can only help at the first divergent field. Equality
of the unchanged continuation makes this a useful check on the branch table.
No private utterances, labels, text or target IDs enter the published report.
"""
from collections import Counter
from itertools import zip_longest
import json
import math
from pathlib import Path
import statistics
import sys


def require(ok, why):
    if not ok:
        raise ValueError(why)


def mismatch(actual, target):
    if actual[0]!=target[0]:
        return "action"
    for pos,(a,b) in enumerate(zip_longest(actual[1],target[1])):
        if a==b:
            continue
        ordinal=("first","second","later")[min(pos,2)]
        if a is None or b is None:
            return ordinal+("-missing" if a is None else "-extra")
        part="value" if a[0]==b[0] else ("name" if a[1]==b[1] else "both")
        return ordinal+"-"+part
    return "exact"


def tag(data, raw, args):
    # Do not open the development export unless all grades, referrals and the
    # extra rule have already been reproduced from this same recording.
    from replay import recount
    from score import contract, V15, END
    from inputs import key, sha, TOKEN
    from tokenizers import Tokenizer
    recount(data)
    require(data["scope"]=="open-development" and data["source"]==sha(raw) and
            "profiles" in data, "complete grades required")
    directory,tokenizer=args
    require(sha(tokenizer.read_bytes())==TOKEN,"tokenizer hash")
    d,_=contract(V15)
    tok=Tokenizer.from_file(str(tokenizer))
    judge=json.loads((directory/"slot-judge.json").read_bytes())
    require(d.key(judge)==d.JUDGE,"open reference hash")
    ref={d.key(r["case"]):(r["action"],r["args"]) for r in judge["dev"]}
    original=[e for e in map(json.loads,raw.splitlines()) if e["event"]=="base"]
    for e,row in zip(original,data["rows"],strict=True):
        require(key(e["case"])==row["id"] and e["ids"][-1]==END,"case mismatch")
        a,*fields=tok.decode(e["ids"][:-1],skip_special_tokens=False).split("|")
        prediction=(a,[f.split("=") for f in fields])
        row["mismatch"]=mismatch(prediction,ref[row["id"]])
    return summarize(data)


def summarize(data):
    stat=Counter()
    by_class={}
    by_fork={}
    require(len(data["rows"])==64,"case count")
    for row in data["rows"]:
        mode=row["mismatch"]
        require((mode!="action")==bool(row["action"]),"action grade")
        first,second=row["first"],row["second"]
        direct=first["base"] in first["direct"]
        fixed=first["base"] in first["corrected"]
        require((mode=="exact")==direct,"original grade")
        require((second["base"] in second["direct"])==direct and
                (second["base"] in second["corrected"])==fixed,"fork base")
        stat["literal_help"]+=int(fixed and not direct)
        stat["literal_harm"]+=int(direct and not fixed)
        group=by_class.setdefault(mode,Counter())
        group["n"]+=1
        group["literal_correct"]+=int(fixed)
        for name,s in (("first",first),("second",second)):
            chosen=s["direct"]
            require(len(chosen)<=1,"two different spellings cannot both be exact")
            if direct:
                continue
            possible=mode in {name+"-"+x for x in ("name","both","missing","extra")}
            require(not chosen or (possible and s["gold_full"]),"impossible name-only rescue")
            if possible:
                tally=by_fork.setdefault(name,Counter())
                tally["mismatched_decision"]+=1
                tally["original_wrong_target_available"]+=s["gold_full"]
                tally["top2_includes_target"]+=s["gold_top2"]
                tally["full_rescues"]+=int(bool(chosen))
                tally["top2_rescues"]+=int(bool(chosen) and s["gold_top2"])
                group["rescues"]+=int(bool(chosen))
                if name=="second" and chosen:
                    tally["close_call"]+=int(38 in chosen)
                    tally["continue_call"]+=int(s["base"]==38)
    times=sorted(r["panel_ms"]/1000 for r in data["rows"])
    stats=dict(panel_total_s=round(sum(times),3),median_panel_s=round(statistics.median(times),3),
               p95_panel_s=round(times[math.ceil(len(times)*.95)-1],3))
    return dict(original=stat,by_first_error=by_class,by_changed_decision=by_fork,times=stats)


if __name__=="__main__":
    print(json.dumps(summarize(json.loads(Path(sys.argv[1]).read_bytes())),indent=2,sort_keys=True))
