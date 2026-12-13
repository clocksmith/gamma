from pathlib import Path
import json, statistics


def read(name):
    return json.loads(Path(name + ".json").read_text())


s, c, x, r = map(read, ["summary", "alternatives", "decision-check", "compact"])
print("""# Development decisions

Methods using both signs pick the lower binary logistic loss on the eight fitting messages. Test columns below concern a development split. A pair counts only if both predictions are right. Fit loss and time are descriptive. Retention counts the four unrelated probes with that method active.

| Method | Sign | Fit loss | Correct /16 | Pairs /8 | Fixed | Lost | Retained /4 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |""")
for arm, rec in list(s["results"].items()) + list(c["selected"].items()):
    if arm in s["choices"]:
        i = s["choices"][arm]
        sign = "–" if i < 0 else ("+" if i % 2 == 0 else "−")
    else:
        sign = "–" if arm == "retrieve" else ("+" if rec["sign"] == 1 else "−")
    l = rec["fit_loss"]
    loss = "–" if l is None else f"{l:.4f}"
    print(
        f"| {arm} | {sign} | {loss} | {rec['dev']} | {rec['pairs']} | {len(rec['fixed'])} | {len(rec['lost'])} | {rec['retain']} |"
    )
for a in ["threshold", "hidden", "gated", "calendar"]:
    v = x[a]
    t = v["retained"] if v["retained"] is not None else "–"
    print(
        f"| {a} | – | – | {v['dev']['correct']} | {v['dev']['complete']} | {len(v['corrected'])} | {len(v['lost'])} | {t} |"
    )
print(
    f"| 304-byte readout | – | – | {r['dev']} | {r['pairs']} | – | – | {r['retain']} |"
)
print("""
The unedited model answered NO on every deadline question. The direct calendar calculation has access to dates and needs no model. Hidden and gated are external linear classifiers. They use final or pre-projection activations respectively. Rank is a native rank-one adapter to the output projection of layer 23.

## All primary programs

Measured displacement is relative to the norm of the selected weights. Preparation includes calibration and generating the expected digest on the CPU. Install and undo include GPU synchronization and hashing the projection, excluding replay. Timings are single observations.

| Curve | Sign | Changed values | Relative move | Prepare ms | Install ms | Undo ms | Largest absolute margin change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |""")
for k, v in s["all"].items():
    i = int(k)
    if i < 0:
        continue
    a = ["nonlinear", "linear", "rotation", "translation"][i // 2]
    sign = "+" if i % 2 == 0 else "−"
    print(
        f"| {a} | {sign} | {v['changed']} | {v['moved']:.6f} | {v['preparation_ms']:.2f} | {v['install_ms']:.2f} | {v['undo_ms']:.2f} | {v['max_margin_change']:.3f} |"
    )
print("""
## Supplemental timing

Setup for the selected sign excludes shared model startup and support extraction. The rank-one adapter reports the time to prepare and activate once. Activation hooks require shader compilation. Retrieval assembles each prompt separately and includes its demonstrations in inference. The final digest check runs even on methods writing no weights. No prefix cache reuse or production latency claim follows.

| Method | Setup ms | Input tokens for 16 | Inference s | Detach ms | Including hash ms |
| --- | ---: | ---: | ---: | ---: | ---: |""")
for k, v in c["selected"].items():
    print(
        f"| {k} | {v['setup_ms']:.2f} | {v['tokens']} | {v['inference_ms'] / 1000:.2f} | {v['detach_ms']:.3f} | {v['verified_ms']:.2f} |"
    )
