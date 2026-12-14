"""Check the numerical record with the C oracle and a second packet/order accounting."""
from pathlib import Path
import hashlib,json,math

def need(v,why):
    if not v:raise ValueError(why)


def digest(file):
    return hashlib.sha256(Path(file).read_bytes()).hexdigest()


def check(data,gold):
    need([v["event"] for v in data]==["host","compared","compared","compared","poison","finished"],"event sequence")
    host,*parts,poison,environment=data
    need(poison["rejected"] and host["levels"]==1280,"validation error")
    need(host["shader"]==digest("pair12.wgsl") and host["sine"]==digest("../lifts/cycle.inc"),"source mismatch")
    need(environment.get("fallback") or any(k in str(environment).lower() for k in
         ("llvmpipe","lavapipe","software","swiftshader")),"expect a software device")
    need([v["name"] for v in parts]==["clean","overflow","nan"],"scenarios")
    summary=[]
    for rec in parts:
        case=gold[rec["name"]]
        labels=case["labels"]
        n=len(case["order"])
        error=case["error"]
        need(rec["returnBytes"]==100 and len(rec["recorded"])==rec["states"]==n,"counts")
        need(rec["bytes"]==n*3*16*3072*4,"bytes")
        need(rec["expectedBytes"]==96*len(case["roots"]),"root size")
        expected=case["roots"]
        # Distinguish sites and identities without importing the tested JS codec.
        ids=json.loads(Path("packet_pins.json").read_bytes())
        need(set(expected)=={".".join(ids[x] for x in r) for r in set(case["order"])|{""}},"program identities")
        sizes={"A":30012,"B":30012,"C":492,"D":1788,"E":6972,"X":492}
        states={}
        old=""
        for request,v in zip(case["order"],rec["recorded"],strict=True):
            desired=request if not error else ""
            need(v["request"]==request and v["code"]==error,"execution status")
            need(v["active"]==sum(sizes[q] for q in desired),"retained size")
            common=len(old)
            while not request.startswith(old[:common]):common-=1
            hops=len(old)+len(request)-2*common
            need(v["upload"]==3*(4+hops*9988),"in-register path")
            need(math.isfinite(v["total_ms"]) and v["total_ms"]>=v["parse_ms"]>=0,"clock")
            tup=tuple(v["trees"])
            need(tup==states.setdefault(desired,tup),"inconsistent revisit")
            need(v["trees"]==expected[".".join(ids[c] for c in desired)],"unknown state")
            old=desired
        need(len(set(states.values()))==len(states)==len(set(case["digests"].values())),"distinct states")
        summary.append(dict(fixture=rec["name"],code=error,requested=n,unique=len(states),
                            bytes=rec["bytes"],workspace=rec["workspace"],return_bytes=rec["returnBytes"],
                            peak_upload=max(r["upload"] for r in rec["recorded"])))
    return dict(checks=summary,rejected_target=poison["rejected"],layers=[11,17,23],height=16,width=3072)

if __name__=="__main__":
    records=[json.loads(r) for r in Path("events.jsonl").read_text().splitlines()]
    print(json.dumps(check(records,json.loads(Path("expected.json").read_bytes())),sort_keys=True,indent=1))
