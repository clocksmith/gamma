"""Time and memory of the diagnostic, including the two failed mechanics trials."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys


def summarize(folder):
    body=(folder/"events.jsonl").read_bytes()
    rows=list(map(json.loads,body.splitlines()))
    monitor=(folder/"monitor.jsonl").read_bytes()
    ticks=list(map(json.loads,monitor.splitlines()))
    select=lambda name:[r for r in rows if r["event"]==name]
    rc=int(folder.with_suffix(".rc").read_text())
    result=dict(events=sha256(body).hexdigest(),monitor=sha256(monitor).hexdigest(),
                source=rows[0]["source"],input=rows[0]["input"],return_code=rc,
                event_span_s=(rows[-1]["at"]-rows[0]["at"])/1000,
                observed_gib_free=min(m["min"] for m in ticks)/2**30)
    if rc!=0:
        return result
    done,=select("complete")
    pipeline,=select("pipeline")
    options=select("optional")
    panels=select("panel")
    base=select("base")
    assert len(options)==len(panels)==len(base)
    assert all(x["index"]==y["index"]==z["index"] for x,y,z in zip(options,panels,base))
    sec=lambda ms:round(ms/1000,6)
    def account(records):
        branches=[b for p in records for b in p["branches"]]
        return dict(choices=len(branches),all_s=sec(sum(b["ms"] for b in branches)),
                    restore_within_s=sec(sum(b["restoreMs"] for b in branches)))
    first=account(panels)
    second=account(options)
    intervals=sum(p["ms"] for p in panels)
    total=sum(b["baseMs"] for b in base)
    spent=sec(total)+first["all_s"]+second["all_s"]
    assert spent<=sec(intervals)<=sec(done["elapsed"]-pipeline["elapsed"])
    assert all(b["restoreMs"]<=b["ms"] for p in options+panels for b in p["branches"])
    assert all(b["signals"]["readoutMs"]<=b["baseMs"] for b in base)
    result.update(cases=len(panels),elapsed_s=sec(done["elapsed"]),
        start_through_pipeline_s=sec(pipeline["elapsed"]),panels_s=sec(intervals),
        remainder_s=sec(done["elapsed"]-pipeline["elapsed"]-intervals),
        bank_check_within_s=[sec(x["ms"]) for x in select("audit")],
        baseline_instrumented_s=sec(total),baseline_median_s=sec(median(b["baseMs"] for b in base)),
        first_readout_within_s=sec(sum(b["signals"]["readoutMs"] for b in base)),
        first=first,second=second,other_in_panels_s=round(sec(intervals)-spent,6),
        initial_capture_within_other_s=sec(sum(b["cap"] for b in base)),
        shared_device_activity_panels=sum(p["peerNs"]>0 for p in panels),
        other_service_engine_ns=sum(p["peerNs"] for p in panels),
        max_concurrent_fork_snapshots_B=max(b["bytes"]+o["bytes"] for b,o in zip(base,options)),
        tracked_device_peak_B=done["peak"],
        sampled_host_rss_max_B=max(r.get("rss",0) for r in rows),
        projection_parameters_B=select("range")[0]["readoutBytes"])
    return result


if __name__=="__main__":
    trials=[summarize(p) for p in map(Path,sys.argv[1:])]
    print(json.dumps(trials,indent=2,sort_keys=True))
