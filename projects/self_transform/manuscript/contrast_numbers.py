"""Read scores and check scope before reporting any teacher advantage."""
import json, statistics
from pathlib import Path

ROOT = Path("../inkling_warp_v12")

def get(file):
    return json.loads((ROOT/file).read_bytes())

def values12():
    r = get("teachers/verdict.json")
    assert r["selected"]=={"code":None,"repair":None}
    arms = r["arms"]
    lines = []
    extra = {}
    for name,title in (("base","Original"),("loop","AntiLoop"),("agent","Hermes"),("half","Hermes at half gain"),("out","Cyber")):
        a = arms[name]
        assert a["body"]==1211 and a["entire"]==2
        assert not a["qualifies_code"] and not a["qualifies_repair"]
        assert a["keep"]==15 and a["keep_change"]["losses"]==0
        rows = [v["scores"] for s in get(f"teachers/observed/{name}.json")["completed"]
                for v in s["rows"] if v["kind"]=="code"]
        assert len(rows)==24
        assert sum(s[-1][4] for s in rows)==a["stop"]
        assert abs(a["nll"]-statistics.mean(statistics.mean(t[1]-t[0] for t in s[:-1]) for s in rows))<1e-8
        if name in ("base","agent"):
            label="base" if name=="base" else "hermes"
            full=statistics.mean(statistics.mean(v[1]-v[0] for v in body) for body in rows)
            extra[label+"Stopped"]=f"{full:.3f}"
            extra[label+"Whole"]=sum(all(v[4] for v in body) for body in rows)
        lines.append(f"{title} & {a['nll']:.3f} & {100*a['token']:.2f} & {a['stop']} & {a['both']} & {a['margin']:.2f} "+r"\\")
    assert all(v["token_lift"]["mean"]<.01 for v in arms.values())
    return dict(**extra,teacherRows="\n".join(lines),
                moreLikely=arms['agent']['loss_drop']['wins'],
                loopMargins=arms['loop']['margin_change']['wins'],
                baseStops=arms['base']['stop'],teacherStops=arms['agent']['stop'],
                bestChange=f"{100*max(b['token_lift']['mean'] for b in arms.values()):.2f}")


def paired_execution():
    action=get("turns/verdict.json")
    assert not action["qualifies"] and not action["retention_breaks"]
    assert action["gains"]==["NEG_read_next_file"] and action["losses"]==["L4e_osc_sort_order"]
    scores=[]
    errors=[]
    for arm,title in (("base","Original"),("loop","AntiLoop")):
        x=action[arm]
        assert x["repeats"]==0 and x["right"]==20 and x["truncated"]==2
        errors.append(x["max_difference"])
        scores.append(f"{title} & {x['right']-x['controls']} & {x['controls']} & {x['repeats']} & {x['tokens']:,} & {sum(x['keep'])} "+r"\\")
    joint=[k for k,x in action['base']['decisions'].items() if x==action['loop']['decisions'][k]=='ok']
    v=[get("turns/episode/"+a+"-scores.json") for a in ("base","loop")]
    ds=[v[1][k]["n"]-v[0][k]["n"] for k in joint]
    assert len(ds)==19 and statistics.median(ds)==0
    assert sum(x<0 for x in ds)==8 and sum(x>0 for x in ds)==7
    shapes=get('response/domain.json')
    assert get('response/rechecked.json')['start']==shapes['sha']
    grids=[g for w in shapes['matrices'].values() for g in w['axes']]
    assert len(grids)==9 and sum(w['words'] for w in shapes['matrices'].values())==21233664
    tables=get("packed_cpu/timings.json")
    lines=[]
    for label,cpu in zip(["Mac, 1 thread","Jupiter, 6 threads"],tables,strict=True):
        for key in ("single","double"):
            d=cpu[key]
            assert d['passes']<d['n']==d['static']==100
            lines.append(f"{label} & {key} & {d['median']:.2f} & {d['by_step'][2]:.2f} & {d['p99']:.2f} & {d['max']:.2f} & {d['passes']} "+r"\\")
    soft=get("doppler/verdict.json")["checks"]
    assert [r['code'] for r in soft]==[0,1,2] and all(r["return_bytes"]==100 for r in soft)
    return dict(turn12Rows="\n".join(scores),turn12Err=f"{max(errors):.6f}",
                cl12Excluded=f"{100*max(r['excluded_fraction'] for r in grids):.5f}",
                cl12Energy=f"{100*max(r['excluded_energy'] for r in grids):.5f}",
                cl12Switches=soft[0]["requested"],cl12ClockRows="\n".join(lines),
                cl12Oracle=f"{get('packed_cpu/amd.json')['oracle_s']:.2f}")
