"""Check the published ledgers with Python's standard library and no corpus."""
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
V2 = HERE.parent/"enwik9-dict-neural-pilot-v2"
TRAIN = "f35c97c117cef50d6650f334befce5415f727139e28d2ff6524e05f1d90bbc68"
TUNE = "6afaf6e59882da65a7c0cf55509af11cc78808a123af3b7bb6aee790338105bc"


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def read(name):
    return json.loads((HERE/name).read_bytes())


def verify_files(base, inventory):
    for name, expected in inventory.items():
        check(hashlib.sha256((base/name).read_bytes()).hexdigest() == expected, name)


def resources(entry, wall):
    check(entry["exit"] == 0 and 0 < entry["wall"] <= wall, "worker failed")
    check(0 <= entry["sampledRSS"] <= entry["childPeakToDate"] <= 2**31, "peak RSS")
    check(0 < entry["cumulativeCPU"] <= 1800, "CPU")


def adaptive(d):
    verify_files(HERE, d["sources"])
    source = (HERE/"context.c").stat().st_size
    ref = read("classes.json")
    rivals = ("xz","zstd","bzip2")
    arms = (*rivals, "A0","A1","A2_16","A2_22")
    check(set(d["streams"])==set(arms), "streams")
    table = {}
    for arm, streams in d["streams"].items():
        frozen = arm=="A0"
        custom = arm not in rivals
        check(set(streams)==({"tune"} if frozen else {"tune","combined","train"}), arm)
        for name, stream in streams.items():
            for phase in ("encode","decode"):
                resources(stream[phase], 600)
            check(stream["rawSha256"]==stream["roundtrip"], "inverse")
            if name == "combined":
                check((stream["trainSha256"],stream["tuneSha256"])==(TRAIN,TUNE), "slices")
                if custom:
                    check(stream["prefixTrace"]==streams["train"]["traceSha256"], "warm state")
            else:
                check(stream["roundtrip"]==(TUNE if name=="tune" else TRAIN), "raw hash")
            if name=="train":
                continue
            condition = "cold" if name=="tune" else "warm"
            offset = int(custom)*128 if name=="tune" else streams["train"]["streamBytes"]
            assets = (4*(256+65536+4*2**22)+8*7*4) if frozen else 0
            fixed = assets+128+int(custom)*source
            p = stream["streamBytes"]-offset
            table[arm,condition] = (p, fixed, 7*p+fixed)
    bars = {c: min(table[k,c][2] for k in rivals)*99//100 for c in ("cold","warm")}
    bars["cold"] = min(2106070,bars["cold"])
    check(len(d["rows"])==13 and {(r["arm"],r["condition"]) for r in d["rows"]}==set(table), "grid")
    for r in d["rows"]:
        a,c = r["arm"],r["condition"]
        p,f,total = table[a,c]
        check((r["payload"],r["fixed"],r["total"])==(p,f,total), a)
        check(r["gap"]==total-bars[c] and r["limit"]==(bars[c]-f)//7, "target")
        if a in rivals:
            continue
        check(abs(r["idealBits"]-8*p-r["idealMinusActualBits"])<1e-6, "rounding")
        check(abs(r["idealMinusActualBits"])<65, "flush")
        check(abs(sum(v["bits"] for v in r["classes"].values())-r["idealBits"])<1e-5, "bits")
        check(all(ref[c][k]==v["count"] for k,v in r["classes"].items()), "strata")
        if a.startswith("A2"):
            for k in ("match","gainOnMatch"):
                check(sum(v["count"] for v in r[k].values())==1000000, "coverage")
            check(abs(sum(v["bits"] for v in r["match"].values())-r["idealBits"])<1e-5, "match")
            base = next(x for x in d["rows"] if x["arm"]=="A1" and x["condition"]==c)
            gain = base["idealBits"]-r["idealBits"]
            check(abs(sum(v["bits"] for v in r["gainOnMatch"].values())-gain)<1e-5, "gain")
    winner = min(("A2_16","A2_22"),key=lambda a: table[a,"cold"][2])
    check(winner==d["result"]["selected"] and bars==d["result"]["bars"], "selection")
    check(100*table["A1","warm"][0]<=95*table["A0","cold"][0], "adaptation")
    for c in bars:
        check(table["A1",c][2] <= bars[c], "adaptive")
        check(100*table[winner,c][2] <= 99*table["A1",c][2], "cache")
    check(d["result"]["decision"]=="b2", "E3 decision")
    return winner, bars


def neural(d, e3):
    manifest = d["manifest"]
    verify_files(HERE, manifest["sources"])
    verify_files(V2, manifest["v2"])
    verify_files(HERE, {"e3.json":manifest["e3"]})
    check(manifest["initialDecision"]==e3["result"], "E3 linkage")
    check(manifest["charged"]==e3["cpuCharged"] and d["cpuCharged"]<=1800, "budget")
    grid = {"byte16":("C6",214,16), "direct":("C6",214,0), "flat470":("C7",470,16),
            "wide":("C7",470,64), "flat163":("C7",163,16), "mapped163":("mapped",163,16),
            "mapped470":("mapped",470,16)}
    rows = d["rows"]
    check(set(rows)==set(grid), "neural grid")
    for tag, (arm,h,r) in grid.items():
        row = rows[tag]
        check((row["arm"],row["hidden"],row["rank"])==(arm,h,r), tag)
        resources(row["usage"], 900)
        check([e["updates"] for e in row["epochs"]]==[3907,7814,11721,15628], "updates")
        n,emb,dim,v,vocab = {"C6":(2000000,4096,128,256,0),"C7":(832198,16384,128,1024,3715),
                             "mapped":(1792265,17664,192,321,11701)}[arm]
        mac = dim*h+(r*(h+v) if r else h*v)
        weights, biases = emb+mac, h+r+v
        assets = weights+4*biases+1024+(6 if r else 4)+vocab
        check(row["parameters"]==weights+biases and row["forwardPerPass"]==n*mac, "shape")
        check(row["trainingMACs"]==12*n*mac and row["trainTargets"]==n, "compute")
        check(assets==row["assetBytes"]==sum(a["bytes"] for a in row["assets"].values()), "cost")
        p = math.ceil(row["bits"]/8)
        check(row["payload"]==p and row["projected"]==7*p+128+assets, "projection")
        for name,bar in (("maxOrdinary",2106070),("maxHistory",1966964),("maxBuffered",2148191)):
            check(row[name]==(bar-assets-128)//7, name)
        check(row["near"]==(100*p<=105*row["maxOrdinary"]), "proximity")
    effects = d["result"]["effects"]
    for k,a,b in (("byteDirect","direct","byte16"), ("flatWide","wide","flat470"),
                  ("flatWidth","flat470","flat163"), ("mappedWidth","mapped470","mapped163")):
        check(abs(effects[k] - (1-rows[a]["bits"]/rows[b]["bits"]))<1e-12, k)
    for width in ("163","470"):
        gap = rows["mapped"+width]["bits"]/rows["flat"+width]["bits"]-1
        check(abs(effects["mappedVsFlat"+width]-gap)<1e-12, width)
    check(d["result"]["widthPass"]==(100*rows["mapped470"]["bits"]<=98*rows["flat470"]["bits"]),
          "width verdict")
    check(d["result"]["decision"]=="b2", "decision")
    return [tag for tag,row in rows.items() if row["near"]]


if __name__ == "__main__":
    first = read("e3.json")
    print("E3", adaptive(first))
    second = read("diagnostics.json")
    print("Neural rows within 5% of target", neural(second, first))
    effects = second["result"]["effects"]
    best = max(effects["byteDirect"], effects["flatWide"])
    print("Output constraint", "binding" if best >= .05 else "not binding" if best < .02 else "inconclusive")
    print("Mapped benefit at H470", second["result"]["widthPass"])
    rows = second["rows"]
    print("One-thread original gap", rows["mapped163"]["payload"] - rows["flat470"]["payload"])
    print("One-thread recovered bytes", rows["mapped163"]["payload"] - rows["mapped470"]["payload"])
