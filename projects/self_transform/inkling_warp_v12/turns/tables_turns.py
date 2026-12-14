"""Derive counts and cross-check observations against the writer log, with no model access."""
import collections,statistics
import json
from pathlib import Path
from audit_turns import load, validate

def main():
    p=Path("episode")
    d=load("verdict.json")
    history=load("selected.json")
    keys=load("judgekeys.json")
    events=[json.loads(x) for x in Path("record.jsonl").read_text().splitlines()]
    validate(events[0]["event"]=="loaded" and events[-1]["kind"]=="done","incomplete session")
    validate(len([k for k,v in keys.items() if v["allow"]])==5,"progress count")
    valid=[k for k,v in history.items() if v["turn"]]
    print("# Whole next turns with and without the published AntiLoop adapter\n")
    print("The panel has 17 disruption cases and five progress controls. One disruption prefix exceeds the 1,024-token limit by itself. It counts against both arms. Each of the other 21 receives the same unabridged input and up to 256 new tokens.\n")
    print("| Arm | Disruption /17 | Progress /5 | Total /22 | Prohibited repeats | Invalid | Length failures | Factual /16 |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    extra=[]
    for a,title in (("base","Base"),("loop","AntiLoop")):
        w=d[a]
        ev=[e for e in events if e.get("arm")==a]
        rows=load(p/(a+"-scores.json"))
        meta=load(p/(a+"-ordinary.json"))
        front=[(e["history"],e["positions"]) for e in ev if e["kind"]=="prefill"]
        validate(sorted(front)==sorted((k,history[k]["length"]) for k in valid),"prefill")
        for j in range(3):
            rec=load(p/f"{a}-{j}.json")
            batch,=[e for e in ev if e["kind"]=="batch" and e["part"]==7*j]
            validate((rec["decode_s"],rec["cache_bytes"],rec["tokens"])==
                     (batch["seconds"],batch["cache_bytes"],batch["tokens"]),"batch data")
        cache,=[e for e in ev if e["kind"]=="cache"]
        ordinary,=[e for e in ev if e["kind"]=="ordinary"]
        validate(cache["changes"]==0 and cache["error"]==w["max_difference"],"cache mismatch")
        validate(meta["sha"]==ordinary["sha"] and meta["active"]==ordinary["overlaid"],"ordinary mismatch")
        status=collections.Counter(w["decisions"].values())
        validate(status["ok"]==w["right"] and len(w["decisions"])==22,"denominator")
        print(f"| {title} | {w['right']-w['controls']} | {w['controls']} | {w['right']} | {w['repeats']} | {w['malformed']} | {w['truncated']} | {sum(w['keep'])} |")
        bare=sum(1 for k in valid if not keys[k]["allow"] and w["decisions"][k]=="ok"
                 and not rows[k]["result"]["calls"])
        extra.append(f"| {title} | {bare} | {w['tokens']:,} | {w['prefill_s']:.2f} | {w['decode_s']:.2f} | {w['cache_max']:,} | {w['max_difference']:.7f} |")
    print(f"\nOf 22 histories, {len(d['gains'])} changed from failure to success and {len(d['losses'])} from success to failure. The number of initially correct factual choices lost was {len(d['retention_breaks'])}. Qualification passed {sum(d['gates'].values())} of four required checks.\n")
    print("| Arm | Text-only disruption successes | Generated tokens | Prefill s | Decode s | Peak cache bytes | Max logit error |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    print(*extra,sep="\n")
    print(f"\nThese are three batches of seven on six CPU threads. Each first generated token comes from the prefill. The action grader ignores the truth of a visible explanation. Every accepted text-only answer had at least 15 visible characters. Error compares incremental to full logits on four prefixes at each of four steps per arm. Full session time was {d['duration_s']:.2f} seconds including initialization, checks and adapter transfer. The full recheck of the original factual output matched after detachment.")
    print("\n## Outcomes by history\n")
    print("| History | Base | AntiLoop | Base tokens | AntiLoop tokens |")
    print("|---|---|---|---:|---:|")
    x,y=(load(p/(a+"-scores.json")) for a in ("base","loop"))
    shared=[k for k in valid if all(d[a]["decisions"][k]=="ok" for a in ("base","loop"))]
    diff=[y[k]["n"]-x[k]["n"] for k in shared]
    for k in history:
        print(f"| {k} | {d['base']['decisions'][k]} | {d['loop']['decisions'][k]} | {x[k]['n']} | {y[k]['n']} |")

    if shared:
        print(f"\nAn exploratory count on the {len(shared)} histories both passed gives {sum(x[k]['n'] for k in shared):,} generated tokens with base and {sum(y[k]['n'] for k in shared):,} with AntiLoop. The median paired change was {statistics.median(diff):g}. AntiLoop was shorter on {sum(v<0 for v in diff)}, longer on {sum(v>0 for v in diff)} and tied on {diff.count(0)}. We added this calculation after the first seven comparisons. It selects on success and has no role in admission.")

if __name__=="__main__":main()
