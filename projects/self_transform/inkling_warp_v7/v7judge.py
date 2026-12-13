"""Independent recount of the builder-authored v7 development screen."""
import base64
from datetime import date, timedelta
import json
import math
from pathlib import Path
import re
import sys


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def recount(path):
    cases = json.loads((path / "deadline.json").read_text())
    d, e = [list(map(json.loads, (path / name).read_text().splitlines()))
            for name in ("d1.jsonl", "e1.jsonl")]
    fit, dev, retain = range(8), range(8, 24), range(24, 28)
    check([c["id"] for c in cases] == list(range(28)) and
          [c["part"] for c in cases] == ["fit"]*8 + ["dev"]*16 + ["retain"]*4, "split")
    gold = [c["gold"] for c in cases]
    for i in range(24):
        start, end = map(date.fromisoformat, re.findall(r"\d{4}-\d\d-\d\d", cases[i]["text"]))
        elapsed = sum((start + timedelta(days=j)).weekday() < 5 for j in range(1, (end-start).days+1))
        check(gold[i] == ("YES" if elapsed > 2 else "NO"), f"calendar mismatch {i}")
        check(cases[i]["pair"] == i//2 + 1 and set(gold[i//2*2:i//2*2+2]) == {"YES","NO"}, "pair")
    check(all(x in ("YES","NO") for x in gold), "gold")
    headers = ["open", "loaded", "layout", "base", "projection"]
    check([r["type"] for r in d] == headers + ["decision"]*28 + ["done"], "base trace")
    check([r["type"] for r in e] == headers + ["packet"]*8 +
          (["on"] + ["obs"]*28 + ["off"])*8 + ["done"], "edit trace")
    before = e[4]["before"]
    check(d[4]["before"] == before and d[3]["root"] == e[3]["root"] and
          d[0]["pin"] == e[0]["pin"] and d[3]["warm"]["scores"] == e[3]["warm"]["scores"],
          "baseline mismatch")

    def read(rows):
        scores = {r["id"]: r["scores"] for r in rows}
        check(set(scores) == set(range(28)), "missing/duplicate IDs")
        pred = {}
        for r in rows:
            y, n = r["scores"]
            check(math.isfinite(y-n) and y != n, "invalid or tied logits")
            pred[r["id"]] = "YES" if y > n else "NO"
            check(pred[r["id"]] == r["answer"], "answer inconsistent with logits")
        losses = []
        for i in fit:
            y, n = scores[i]
            z = (n-y) if gold[i] == "YES" else (y-n)
            losses.append(max(0, z) + math.log1p(math.exp(-abs(z))))
        return pred, math.fsum(losses)/len(fit)

    base = read(d[5:-1])
    def summary(trial):
        pred, loss = trial
        correct = {i for i in pred if pred[i] == gold[i]}
        return dict(fit_loss=loss, fit=len(correct.intersection(fit)),
                    dev=len(correct.intersection(dev)), dev_yes=sum(pred[i]=="YES" for i in dev),
                    pairs=sum({i,i+1} <= correct for i in dev[::2]),
                    retain=len(correct.intersection(retain)),
                    retention_losses=sum(base[0][i]==gold[i] and i not in correct for i in retain))

    trials, signs = {}, {}
    for j, packet in enumerate(e[5:13]):
        on, *rows, off = e[13+30*j:43+30*j]
        f, s = packet["f"], packet["sign"]
        check(f in range(4) and s in (-1, 1) and (f,s) not in trials and
              all((r["f"],r["sign"]) == (f,s) for r in (on,off)) and
              all(r["idx"] == j for r in [on,*rows,off]), "trial identity")
        trials[f,s] = read(rows)
        signs.setdefault(f, {})[s] = dict(summary(trials[f,s]),
            applied=packet["expected"] == on["apply"]["state"] != before,
            restored=off["undo"]["state"] == before,
            replay=all(off["replay"][k] == e[3]["warm"][k] for k in ("tokens","scores","answer")),
            relative=packet["relative"], movement_ok=0.495 <= packet["relative"] <= 0.505,
            changed=packet["count"], packet_bytes=len(base64.b64decode(packet["packet"],validate=True)))
    selected = {}
    for f in signs:
        check(trials[f,1][1] != trials[f,-1][1], "ambiguous polarity")
        s = min((-1,1), key=lambda s: trials[f,s][1])
        selected[f] = dict(sign=s, **summary(trials[f,s]))
    def diff(f,g):
        a,b = (trials[k,selected[k]["sign"]][0] for k in (f,g))
        return len({cases[i]["pair"] for i in dev if a[i] != b[i]})
    for f in selected:
        selected[f]["different_pairs"] = {g:diff(f,g) for g in selected if f!=g}
    baseline = summary(base)
    errors = 8 - baseline["pairs"]
    headroom = errors >= 6 and baseline["dev"] >= 4
    checks = {k:sum(r[k] for group in signs.values() for r in group.values())
              for k in ("applied","restored","replay","movement_ok")}
    gains = {"base": selected[1]["dev"] - baseline["dev"]}
    gains.update({str(f):selected[1]["dev"] - selected[f]["dev"] for f in (0,2,3)})
    gate = (headroom and min(gains.values()) >= 2 and selected[1]["retention_losses"] == 0
            and diff(1,0) >= 6 and all(n == 8 for n in checks.values()))
    return dict(base=baseline, calendar_agreement=24, dev_pairs_with_base_error=errors,
                headroom=headroom, by_sign=signs, selected=selected, checks=checks,
                candidate_f=1, linear_f=0, gains=gains, candidate_gate=gate)


if __name__ == "__main__":
    print(json.dumps(recount(Path(sys.argv[1])), sort_keys=True, allow_nan=False))
