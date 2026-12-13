"""Connect the final experiment to the checked decision and cost records."""

import json
from pathlib import Path
from statistics import median


def projection_values():
    root = Path("../inkling_warp_v7")
    get = lambda name: json.loads((root / (name + ".json")).read_text())
    primary, extra, probes, packed = map(
        get, ["summary", "alternatives", "decision-check", "compact"]
    )
    reuse = get("cache")
    assert not reuse["raw_differences"] and not reuse["forced_disagreement"]
    assert reuse["arms"]["cached"]["correct"] == extra["selected"]["retrieve"]["dev"]
    assert not primary["passes"]
    curves = primary["results"]
    selected = extra["selected"]
    trials = list(primary["all"].values())
    results = []
    for name, record in [
        ("Unedited", curves["base"]),
        ("Proportional shears", curves["linear"]),
        ("Nonlinear shears", curves["nonlinear"]),
        ("Rotation", curves["rotation"]),
        ("Translation", curves["translation"]),
        ("Scrambled nonlinear", selected["random"]),
        ("Linear activation", selected["linear-act"]),
        ("Nonlinear activation", selected["nonlinear-act"]),
        ("Resident rank-one adapter", selected["rank"]),
        ("Retrieved examples", selected["retrieve"]),
        ("Threshold only", probes["threshold"]),
        ("External sign classifier", packed),
        ("Calendar calculation", probes["calendar"]),
    ]:
        if isinstance(record["dev"], dict):
            d = record["dev"]["correct"]
            p = record["dev"]["complete"]
            t = record["retained"]
        else:
            d, p, t = record["dev"], record["pairs"], record["retain"]
        results.append(
            f"{name} & {d} & {p} & {t if t is not None else '--'} " + chr(92) * 2
        )
    return dict(
        cachedSeconds=f"{reuse['arms']['cached']['total_ms']/1000:.2f}",
        coldSeconds=f"{reuse['arms']['cold']['total_ms']/1000:.2f}",
        cacheHits=reuse["hits"],
        orderedBase=probes["base"]["dev"]["oriented"],
        orderedLinear=probes["linear"]["dev"]["oriented"],
        orderedNonlinear=probes["nonlinear"]["dev"]["oriented"],
        projectionRows="\n".join(results),
        verifiedProjection=f"{median(t['undo_ms'] for t in trials if 'undo_ms' in t):.2f}",
        maxMove=f"{curves['nonlinear']['max_margin_change']:.2f}",
        projectionCost=selected["rank"]["details"]["bytes"],
        sharedCorrect=packed["dev"],
        projectionBytes=packed["bytes"],
    )
