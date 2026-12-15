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
v5 = Path("../inkling_warp_v5")
counts = readjson(v5 / "iq03.json")
formatter = readjson(v5 / "format.json")
for i, name in enumerate(("strict-range-string", "tensor-byte-range")):
    t = v3["tasks"][name]
    raw = counts[name]["target"]
    assert raw["IQ03"] == t["metrics"]["edit"]["exact"] == formatter[name]["correct"]["edit"]
    assert raw["base"] == t["metrics"]["base"]["exact"] == formatter[name]["correct"]["base"]
    assert raw["losses"] == 0 and not formatter[name]["format_only"]
    assert counts[name]["arithmetic"]["IQ03"] == counts[name]["arithmetic"]["base"] == 8
    for key, number in dict(start=raw["base"], end=raw["IQ03"],
                            formatted=formatter[name]["correct"]["format"],
                            length=t["packet_bytes"], seconds=f"{t['undo_ms']/1000:.2f}").items():
        values[key+str(i)] = number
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


alias = readjson(v5 / "alias.json")
policies = alias["score"]["arms"]
values["swapundo"] = f"{alias['verified_ms'][1]:.2f}"
values["policyrows"] = "\n".join(
    f"{label} & {policies[k]['correct']}/12 & {policies[k]['both_correct_pairs']}/6 & "
    + str(policies[k]['wrong_no']) + r" \\"
    for label, k in [
        ("Unedited", "base"),
        ("Four demonstrations", "examples"),
        ("Paired attention edit (500 B)", "contrast"),
        ("Embedding exchange (52 B)", "swap"),
        ("Rewrite source field", "rewrite"),
        ("Lookup from examples", "lookup"),
    ]
)
assert alias["matched_rewrite"] == 12 and alias["allows_composition"]
assert policies["base"]["wrong_no"] == policies["contrast"]["wrong_no"] == 6
assert alias["collision"]["2-birch"] == dict(original="YES", swapped="NO")


joint = readjson(v5 / "combo.json")
j = joint["arms"]
ids = joint["correct_ids"]
assert ids["both"] == ids["joint"] == ids["formatted"]
assert joint["development_gates"] == {"joint": True, "both": True}
assert j["joint"]["refusal_misses"] == j["joint"]["malformed"] == 0
assert j["joint"]["wrong_payloads"] == 3
values["jointrows"] = "\n".join(
    f"{label} & {j[key]['correct']}/12 & {j[key]['both_correct_pairs']}/6 & "
    + str(joint["costs"].get(key if key != "formatted" else "text", {}).get("requests", 0))
    + r" \\"
    for label, key in [
        ("Base", "base"),
        ("Policy demonstrations", "prompted"),
        ("Source rewrite", "rewrite"),
        ("Rewrite with range LoRA", "lora"),
        ("Both programs", "joint"),
        ("Staged programs", "both"),
        ("Staged rewrite", "text"),
        ("Staged rewrite and formatter", "formatted"),
        ("Direct rule", "lookup"),
    ]
)


sw = joint['switches']
assert [x['type'] for x in sw[1:5]] == ['swap','move','swap','move']
values['switchon'] = f"{sum(x['verifiedMs'] for x in sw[1:3]):.2f}"
values['switchoff'] = f"{sum(x['verifiedMs'] for x in sw[3:5]):.2f}"
values['adapterbytes'] = f"{sw[-3]['bytes']:,}"
values['adapteron'] = f"{sw[-2]['ms']:.2f}"
values['adapteroff'] = f"{sw[-1]['ms']:.2f}"


post = readjson(v5 / "postprocess.json")
assert all(post[a]["same_as_joint"] and post[a]["after"]==9 for a in ("lora","rewrite"))
free = readjson(v5 / "dispatch.json")
assert not free["gate"] and not free["verified_ms"]
assert free["arms"]["weights"]["correct"] == free["arms"]["base"]["correct"] == 3
assert free["arms"]["fixed"]["correct"] == 8
assert [a == b for a,b in zip(free["commands"],free["expected"])] == [False, True, False, False]


route = readjson(v5 / 'choice.json')
assert route['gate'] and len(route['verified_ms']) == 4
assert route['arms']['fixed']['correct'] == route['arms']['text']['correct']
values.update(routebase=route['arms']['base']['correct'],
              routeedit=route['arms']['weights']['correct'],
              routetext=route['arms']['text']['correct'],
              routecost=f"{sum(route['inference_ms'])/1000:.2f}")


values["timings"] = "\n".join(
    f"{label} & {cost['requests']} & {cost['tokens']} & {cost['generate_ms']/1000:.2f}" + r" \\"
    for label,key in [
        ("Base","base"), ("Rewrite","rewrite"), ("Policy demonstrations","prompted"),
        ("Rewrite and LoRA","lora"), ("Both programs","joint"),
        ("Staged programs","both"), ("Staged rewrite","text")]
    for cost in [joint['costs'][key]]
)


cache = readjson(v5 / "cached.json")
assert cache["eligible"] and cache["reuse"] == [0]+[205]*11
values["cachedseconds"] = f"{cache['total_ms']/1000:.2f}"
values["cachemb"] = f"{cache['allocated']/1e6:.1f}"


mixed = readjson(v5 / "stream.json")
assert mixed["actions"]=="EEAFA" and mixed["outputs"]["weights"]==mixed["outputs"]["text"]
assert mixed["correct"]==dict(base=6,weights=8,text=8,fixed=10) and not mixed["gate"]
pretty = {"A":"Leave alone", "B":"Range", "C":"Green", "D":"Blue",
          "E":"Green and range", "F":"Blue and range"}
tasks = ["Green, decision", "Green, range", "Arithmetic", "Blue, range", "Range only"]
assert mixed["expected_actions"] == "CEAFB"
scores = mixed["correct_by_record"]
values["mixedrows"] = "\n".join(
    f"{tasks[i]} & {pretty[action]} & " +
    " & ".join(str(sum(scores[k][2*i:2*i+2])) for k in ("base","weights","text","fixed")) + r" \\"
    for i,action in enumerate(mixed["actions"])
)
values["chosen"] = sum(a==b for a,b in zip(mixed["actions"],mixed["expected_actions"]))
values["choicecost"] = f"{mixed['selected_ms']/1000:.2f}"
values["nchoice"] = mixed['charged_scoring_calls']
values["editedcost"] = f"{mixed['generation_ms']['weights']/1000:.2f}"
values["fixedcost"] = f"{mixed['generation_ms']['fixed']/1000:.2f}"


from fork_numbers import fork_values
values.update(fork_values())
from projection_numbers import projection_values
values.update(projection_values())
from lattice_numbers import lattice_values
values.update(lattice_values())
from audit_numbers import audit_values
values.update(audit_values())
from recurrent_numbers import recurrent_values
new_values = recurrent_values()
assert not values.keys() & new_values.keys()
values.update(new_values)
from narrative_numbers import narrative_values
narrative = narrative_values()
assert not values.keys() & narrative.keys()
values.update(narrative)
from signature_numbers import signature_values
signatures = signature_values()
assert not values.keys() & signatures.keys()
values.update(signatures)
from extent_numbers import extent_values
extent = extent_values()
assert not values.keys() & extent.keys()
values.update(extent)
from fold_numbers import fold_values
fold = fold_values()
assert not values.keys() & fold.keys()
values.update(fold)
from readout_numbers import readout_values
from decision_rank_numbers import values as rank_values
from public_numbers import public_values
from binding_numbers import binding_values
from response_numbers import response_values
from constraint_numbers import constraint_values
from finite_numbers import finite_values
from plane_numbers import plane_values
from native_phase_numbers import native_phase_values
from gauge_numbers import gauge_values
from resident_numbers import resident_values
from motion_numbers import motion_values
from parity_numbers import parity_values
from experiment_numbers import experiment_values
from many_numbers import many_values
from change_numbers import changes
from phase_numbers import phase_values
from contrast_numbers import values12,paired_execution
from language_numbers import edited_programs,sharing_limits,hybrid_run
from implementation_numbers import local_experiment,source_domain
from followup_numbers import completed_precision,decision_check,outside_check,recovery_check,history_check,grid_numbers,paired_grid
from boundary_numbers import precision_intervals,carry_effects,micro_effects
from live_numbers import live_values
from joint_numbers import joint_values,duel_values
for module in (readout_values, rank_values, public_values, binding_values, response_values, constraint_values, finite_values, plane_values, native_phase_values, gauge_values, joint_values, duel_values, resident_values, motion_values, parity_values, experiment_values, many_values, changes, live_values, phase_values, values12, paired_execution, edited_programs, sharing_limits, hybrid_run, local_experiment, source_domain, precision_intervals, carry_effects, micro_effects, completed_precision, decision_check, outside_check, recovery_check, history_check, grid_numbers, paired_grid):
    results = module()
    assert not values.keys() & results.keys()
    values.update(results)
from native_numbers import native_values
from call_numbers import call_ranks, call_spectra
from service_numbers import replay, head_costs
from transfer_numbers import (transfer_values, response_values as shared_responses,
                              partner_values, direct_values, switch_values, vocabulary_values)
calls = (call_ranks() | call_spectra() | replay() | head_costs()
         | transfer_values() | shared_responses() | partner_values()
         | direct_values() | switch_values() | vocabulary_values())
assert not calls.keys() & values.keys()
values.update(calls)
native = native_values()
assert not values.keys() & native.keys()
values.update(native)
from optimization_numbers import extended_values
extended = extended_values()
assert not values.keys() & extended.keys()
values.update(extended)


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
A classifier can read the same hidden state as the language model. These
controls isolate what the proposed mechanism contributes.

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
tail = tail.replace(r"\footnotesize", r"\fontsize{8.5}{9.0}\selectfont")

def pages(*parts):
    return "\n".join(fill(Path(part + ".tex").read_text()) for part in parts)


def appendix(key, title, *parts):
    # Retain the page breaks within each study, but put the first
    # subsection on the same page as its enclosing title.
    after = pages(*parts).lstrip().removeprefix(r"\clearpage").lstrip()
    return "\n\\clearpage\n\\section{" + title + "}\\label{app:" + key + "}\n" + after


main = (
    start
    + pages("abstract")
    + body
    + pages("inkling", "editor", "fold", "readout", "readout_results", "sites", "generation_result")
    + related
    + pages("conclusion")
    + "\n"
    + tail[:tail.index(r"\end{document}")]
)
supplement = (
    r"\clearpage\appendix"
    + appendix("choices", "Composition and choice", "convention", "decision", "decision_results")
    + appendix("internal", "Interventions inside the model", "coupled",
               "projection_results", "lattice", "lattice_results", "audit", "factors")
    + appendix("policies", "Evidence and policy decisions", "recurrent", "optimization",
               "narrative", "signature", "adapter_limits", "binding")
    + appendix("readout", "Rank, packing and recovery", "extent", "decision_rank", "slots", "native")
    + appendix("real", "Fitting and serving trained adapters", "resident", "public",
               "response", "constraint", "finite", "plane", "sphere")
    + appendix("library", "What can the changed weights store?", "native_phase",
               "gauge", "joint", "library", "rate", "parity", "experiment", "many")
    + appendix("changes", "A local advantage over a trained adapter", "changes", "change_audit")
    + appendix("serving", "What does an exact recovery preserve?", "retry", "active", "fleet", "observation", "trained_rows", "home_users", "shared_directions")
    + appendix("specialization", "Which changes alter the answer?", "teachers", "whole_turn", "resident_pairs", "checked_pairs")
    + appendix("language", "Generating programs with a reversible edit", "generation_table", "generation_rank", "generation_deploy", "generation_threshold", "generation_domain", "range_proof", "range_controls", "micro_result", "preserving_words")
    + appendix("behavior", "Which decisions require a specialist?", "deciding_tokens", "outside_programs", "call_ranks", "call_spectra")
    + appendix("recovery", "What does exact restoration cost?", "recovery_index", "recovery_code", "recovery_history", "recovery_grid", "recovery_pairs", "recovery_service", "recovery_bursts")
    + appendix("transfer", "Which changes carry the specialist's behavior?",
               "transfer", "transfer_response", "transfer_partners", "transfer_task", "transfer_calls")
)
(work / "main.tex").write_text(main + supplement + "\n\\end{document}\n")
Path("numbers.json").write_text(json.dumps(values, indent=2) + "\n")
