"""Rebuild the next working text from the read-only v1 release and study receipts."""

import hashlib, json, statistics, tarfile
from pathlib import Path

v1 = Path("../../../docs/papers/self-transform-matched-state")
work = Path("build")
work.mkdir(exist_ok=True)
arc = v1 / "arxiv-submission.tar.gz"
assert (
    hashlib.sha256(arc.read_bytes()).hexdigest()
    == "78f8558d1bd84349f9c1941a20084c4176f79da09db57f4dd16f046c4aea3f36"
)
with tarfile.open(arc) as tf:
    for f in [
        "main.bbl",
        "references.bib",
        "fork-exhibit.tex",
        "update-exhibit.tex",
        "fig-paired-audit.pdf",
        "fig-trajectories.pdf",
    ]:
        (work / f).write_bytes(tf.extractfile(f).read())
    original = tf.extractfile("main.tex").read().decode()
    digits = [
        json.load(tf.extractfile("anc/" + study + "/independent-score.json"))
        for study in ["digits", "digits_three_arm"]
    ]


def effect(r, candidate, reference):
    return 100 * statistics.median(
        (a[reference] - a[candidate]) / a[reference] for a in r["per_seed_nll"]
    )


first, second = digits
gain = effect(first, "evolving_retain", "static_parent")
matched = effect(first, "evolving_reset", "fixed_reset")
frozen = effect(second, "evolving_reset", "frozen_learned_reset")
for m, val in [
    (gain, first["static_vs_evolving_retain"]),
    (matched, first["matched_proposer"]["reset"]),
    (frozen, second["frozen_learned_to_evolving"]["reset"]),
]:
    assert abs(m - 100 * val["median"]) < 1e-8
print(gain, matched, frozen)
v4 = Path("../inkling_warp_v4")
v2 = Path("../inkling_warp_v2")


def readjson(p):
    return json.loads(p.read_text())


def stream(p):
    return list(map(json.loads, p.read_text().splitlines()))


v3 = readjson(Path("../inkling_warp_v3/summary.json"))
d = readjson(v2 / "diagnose-summary.json")["arms"]
inv = readjson(v2 / "inverse-summary.json")
prof = next(
    r
    for r in stream(v4 / "profile2.jsonl")
    if r["type"] == "profile" and r["sign"] == -1
)
dev = stream(v4 / "dev.jsonl")
loss = {r["kind"]: r["mean"] for r in dev if r["type"] == "nll"}
changes = {r["kind"]: r["norm"] for r in dev if r["type"] == "movement"}
values = dict(
    stopped=f"{gain:.2f}",
    matched=f"{matched:.2f}",
    frozen=f"{frozen:.2f}",
    N=sum(c["task"] != "retention" for c in readjson(v2 / "fresh/cases.json")),
    packet=(v4 / "lift.bin").stat().st_size,
    correct=v3["total_exact"]["edit"],
    base=v3["total_exact"]["base"],
    lora=v3["total_exact"]["lora"],
    fixes=sum(len(r["endpoints_already_present"]) for r in v3["tasks"].values()),
    gap=v3["total_exact"]["edit"] - v3["total_exact"]["base"],
    saved=f"{inv['integer_bytes'] / 1e6:.1f}",
    iq0=inv["packet_bytes"][0],
    iq1=inv["packet_bytes"][1],
    examples=len(d["icl"]["exact"]["ids"]),
    foil=len(d["trajectory"]["exact"]["ids"]),
    prefill=f"{prof['scoreMs'] / 1000:.2f}",
    total=f"{prof['elapsedMs'] / 1000:.2f}",
    raw=f"{loss[-1]:.4f}",
    rows="\n".join(
        f"{label} & {changes[i]:.4f} & {loss[i]:.5f} " + r"\\"
        for i, label in enumerate(
            [
                "Translation",
                "Coupled integer lifting",
                "Scalar interval exchange",
                "Paired rotation",
            ]
        )
    ),
)
assert values["correct"] == v3["total_exact"]["trajectory"]
assert values["base"] == v3["total_exact"]["native"]
res = readjson(v4 / "fresh/score.json")
metrics = readjson(v4 / "summary.json")
arms = res["arms"]
values.update(
    unseen=res["n_range"],
    init=arms["base"]["exact"],
    learned=arms["lift"]["exact"],
    fmt=arms["format"]["exact"],
    labels=arms["lift"]["ordered_endpoints"],
    retained=arms["lift"]["retained"],
    fixed=len(metrics["corrections"]),
    p=f"{arms['lift']['vs_base']['exact']['p_one_sided']:.4f}",
    rule=metrics["direct_rule"],
    on=f"{metrics['verified_ms'][0]:.1f}",
    off=f"{metrics['verified_ms'][1]:.1f}",
    tokens=metrics["base"]["prompt_tokens"],
    gen=f"{metrics['lift']['generation_ms'] / 1000:.2f}",
    basegen=f"{metrics['base']['generation_ms'] / 1000:.2f}",
)
decision = readjson(v4 / "decision-summary.json")["arms"]
values.update(
    {
        k: len(decision[arm]["correct"])
        for k, arm in [
            ("eligible", "base"),
            ("learner", "classifier"),
            ("prompted", "examples"),
            ("together", "stack-joint"),
            ("ungated", "base-joint"),
            ("modelled", "model-gate"),
            ("predicate", "fixed-gate"),
        ]
    }
)
values["ndev"] = len(readjson(v4 / "decision.json")["dev"])
values["selected"] = 112
values["codec"] = sum(
    (v4 / f).stat().st_size
    for f in ["compact.mjs", "gpu.mjs", "compact.wgsl", "device.js"]
)
values["temp"] = 2 * (3072 + 2304) * 4
values["scale"] = 2 * 2304 * 4
values["pass4"] = round(readjson(v4 / "decision-summary.json")["fit_ms"] / 1000, 2)
values["historical"] = round(statistics.median(inv["transitions_ms"][1:4:2]) / 1000)
values["count"] = len(stream(v4 / "fresh/predictions.jsonl")) // 3
values["rankcost"] = len(json.loads((v4 / "packets.json").read_text())[1]["hex"]) // 2
assert values["rankcost"] == values["packet"]


def fill(s):
    for k, v in values.items():
        s = s.replace("@" + k + "@", str(v))
    assert "@" not in s
    return s


title = "What Does a Self-Transforming System Learn?"
subtitle = "Attributing Gains in Learned Optimizers and Reversible Weight Edits"
start = (
    original[: original.index(r"\title{")]
    + r"""\title{\vspace{-2.5em}\textbf{"""
    + title
    + r"""}\\[.2em]\large """
    + subtitle
    + r"""}
\author{Anthony Robledo \\ \small D4DA Research, New York, NY}
\date{\small Working draft}
\hypersetup{pdftitle={"""
    + title
    + r"""},pdfauthor={Anthony Robledo}}
\begin{document}
\maketitle
\begin{abstract}
"""
)
body = original[
    original.index(r"\end{abstract}") : original.index(r"\section{Related Work")
]
body = body.replace(
    "The two experiments differ", "The two optimizer experiments differ"
)
body = body.replace(
    r"\input{fork-exhibit.tex}",
    r"""A model can benefit from the work it has already done. To measure what its
method of changing itself adds, we must identify that work and give a
control access to it. An optimizer can keep training after the checkpoint.
A formatter can read numbers the language model has already generated.
Both controls leave the proposed mechanism out while preserving a simpler
way to improve the observed result.

\input{fork-exhibit.tex}""",
)
related = original[
    original.index(r"\section{Related Work") : original.index(
        r"\newpage\paragraph{Conclusion.}"
    )
]
related = related.replace(
    "Our evidence concerns two optimizers.",
    "Our optimizer evidence concerns two systems.",
)
tail = original[original.index(r"\noindent AI coding assistants") :]
assert (
    arms["base"]["ordered_endpoints"]
    == arms["lift"]["ordered_endpoints"]
    == arms["format"]["ordered_endpoints"]
)
assert decision["base"]["correct"] == decision["classifier"]["correct"]
assert decision["stack-joint"]["correct"] == decision["base-joint"]["correct"]
assert metrics["vs_formatter"] == {"fixed": [], "lost": []}
tail = tail.replace(r"\footnotesize", r"\fontsize{8.5}{9.5}\selectfont")
full = (
    start
    + fill(Path("abstract.tex").read_text())
    + body
    + fill(Path("inkling.tex").read_text())
    + related
    + fill(Path("conclusion.tex").read_text())
    + "\n"
    + tail
)
(work / "main.tex").write_text(full)
Path("numbers.json").write_text(json.dumps(values, indent=2) + "\n")
