"""Bounded neural explanations. The E3 decision must already exist."""
import json
from pathlib import Path
import sys

from adapt import SOURCES, scores, sha
from bounded import Budget, files
from labels import ROOT, V2, require

# The last field is the reviewed CPU estimate, never an extension of the cap.
GRID = {
    "byte16": ("C6",214,16,84), "direct": ("C6",214,0,196),
    "flat470": ("C7",470,16,102), "wide": ("C7",470,64,189),
    "flat163": ("C7",163,16,48), "mapped163": ("mapped",163,16,142),
    "mapped470": ("mapped",470,16,374),
}
PIN = "b0fc21a6c4142143fdc91aefcdd681a280e27bc5912381a4d6c3979368890746"


def provenance():
    require(sha(ROOT/"e3.json")==PIN, "E3 receipt")
    e3 = json.loads((ROOT/"e3.json").read_bytes())
    require(e3["sources"] == files(*SOURCES) and e3["result"] == scores(e3["rows"]), "E3")
    old = json.loads((V2/"screen.json").read_bytes())
    v2 = {k: sha(V2/k) for k in ("learn.cpp", "ledger.py", "mapping.py")}
    require(all(old["manifest"]["sources"][k]==v for k,v in v2.items()), "v2 drift")
    return dict(v2=v2, sources=files("neural.py", "diagnose.py", "bounded.py", "labels.py"),
                e3=PIN, charged=e3["cpuCharged"], initialDecision=e3["result"])


def explain(rows, e3):
    require(set(rows)==set(GRID), "missing neural rows")
    def ratio(a,b):
        return rows[a]["bits"]/rows[b]["bits"]
    effects = dict(byteDirect=1-ratio("direct","byte16"), flatWide=1-ratio("wide","flat470"),
                   flatWidth=1-ratio("flat470","flat163"), mappedWidth=1-ratio("mapped470","mapped163"),
                   mappedVsFlat163=ratio("mapped163","flat163")-1,
                   mappedVsFlat470=ratio("mapped470","flat470")-1)
    close = [k for k in GRID if rows[k]["near"]]
    decision = e3["decision"] if e3["supports"] else ("a" if e3["refutes"] and close else "c")
    return dict(effects=effects, near=close, decision=decision,
                widthPass=ratio("mapped470","flat470")<=0.98,
                recoveredBytes=23662-(rows["mapped470"]["payload"]-rows["flat470"]["payload"]))


def run(corpus, dest):
    info = provenance()
    dest.mkdir()
    budget = Budget(dest, previous=info["charged"]+10)
    (dest/"manifest.json").write_text(json.dumps(info, sort_keys=True))
    budget.run("build", ["g++","-O3","-std=c++17","-Wall","-Wextra","-Werror","-pedantic",
                         V2/"learn.cpp","-o",dest/"learn"])
    builder = sha(dest/"learn")
    require(builder==json.loads((V2/"screen.json").read_bytes())["manifest"]["builder"], "builder")
    rows = {}
    for tag, (arm,h,r,estimate) in GRID.items():
        require(provenance()==info, "input drift")
        path = dest/(tag+".json")
        print("start", tag, "budget spent", budget.spent(), flush=True)
        usage = budget.run(tag, [sys.executable, "-B", "-u", ROOT/"neural.py", arm, str(h),
                                 str(r), corpus, path], stdout=dest/(tag+".out"), wall=900,
                           estimate=estimate)
        row = json.loads(path.read_bytes())
        require((row["arm"],row["hidden"],row["rank"])==(arm,h,r), "wrong row")
        require([x["updates"] for x in row["epochs"]]==[3907,7814,11721,15628], "updates")
        require(provenance()==info, "input drift")
        rows[tag] = dict(row, usage=usage)
        print(tag, row["bits"], row["payload"], row["assetBytes"], usage, flush=True)
    result = explain(rows, info["initialDecision"])
    out = dict(manifest=info, builder=builder, rows=rows, result=result, cpuCharged=budget.spent())
    (dest/"diagnostics.json").write_text(json.dumps(out, sort_keys=True, indent=2)+"\n")
    print(result, flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]))
