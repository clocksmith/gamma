"""Create the public field-choice count tables only from the deidentified observations."""
import json
from pathlib import Path
import sys

from replay import recount
from gates import FORKS, ARMS


def rows(record):
    report,coverage,scores,picks=recount(record)
    requests={r["id"]:r for r in record["rows"]}
    yield "# Field choice counts"
    yield ""
    yield "The input is [64 open observations](observations.json). Each ceiling allows the referee to decline any choice. A rescue needs an entirely correct tool call. At risk counts correct originals with at least one damaging alternative. Nothing here measures an actual teacher."
    yield ""
    yield "## All legal decisions"
    yield ""
    yield "Reference coverage includes the expected name or end marker even if the existing action or prefix is already wrong. Upper bounds for each fork include all 64 original requests. Raw errors are grouped by the first disagreement."
    yield ""
    yield "| Position | Can change | Branches | Reference available | In top two | Best span agrees with greedy |"
    yield "| --- | ---: | ---: | ---: | ---: | ---: |"
    for k in FORKS:
        c=coverage[k]
        same=sum(r["top2"][0]==r["base_role"] for r in scores[k].values())
        yield f'| {k} | {c["opportunities"]} | {c["branches"]} | {c["gold_full"]} | {c["gold_top2"]} | {same} |'
    yield ""
    yield "| Outcome | Baseline | First rescues | Next rescues | Shared rescues | Either | Either in top two | Perfect case and position |"
    yield "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
    for a in ARMS:
        r=report["available"][a]
        top={i for f in FORKS for i,s in scores[f].items() if s[a]["top2"]["rescue"]}
        yield f'| {a} | {report["base"][a]} | {r["first"]} | {r["second"]} | {r["both"]} | {r["either"]} | {len(top)} | {r["perfect_at_budget"]} |'
    yield ""
    yield "## Frozen selections"
    yield ""
    yield "Each row refers at most 16 distinct requests. Can rescue uses the full menu. Top two limits choices to the two highest scores. The ceiling equals the appropriate original score plus full rescues."
    for a in ARMS:
        yield ""
        yield "### "+("Direct generation" if a=="direct" else "After deterministic lookup")
        yield ""
        yield "| Selection | Selected | Already exact | Wrong action | Can rescue | Top two | At risk | Ceiling /64 |"
        yield "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
        for name,chosen in picks.items():
            r=report["gated"][name][a]
            correct=sum(scores[f][i][a]["base"] for i,f in chosen)
            action=sum(not requests[i]["action"] for i,f in chosen)
            assert correct+action+r["full"]<=len(chosen)
            yield f'| {name} | {len(chosen)} | {correct} | {action} | {r["full"]} | {r["top2"]} | {r["at_risk"]} | {r["ceiling"]} |'
    yield ""
    yield "## Extra lookup from 32 actions"
    yield ""
    yield "Both rules use the original four retrieved examples for generation. The number in the rule name limits how many earlier examples each action record can store. Changed counts proposed changes to a name or stop decision. Unavailable counts proposals rejected as illegal. Gains and losses refer to the same baseline before that rule."
    yield ""
    yield "| Rule | Bytes across actions | Changed | Unavailable | Direct gains | Losses | Direct exact | With lookup gains | Losses | With lookup exact |"
    yield "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
    for name,p in sorted(record["profiles"].items()):
        size=record["extra"]["sizes"][name[-1]]["total"]
        cells=[name,size,p["changed"],p["skipped"]]
        for a in ARMS:
            cells.extend(p[a][k] for k in ("rescue","spoil","exact"))
        yield "| "+" | ".join(map(str,cells))+" |"
    yield ""
    yield "## First disagreement before lookup"
    yield ""
    yield "Both means name and value differed. Missing and extra compare whether a second field should have been emitted. The last column counts rescues by either intervention without lookup."
    yield ""
    yield "| First disagreement | Requests | Exact after lookup alone | Possible raw rescues |"
    yield "| --- | ---: | ---: | ---: |"
    for name,p in sorted(record["diagnosis"]["by_first_error"].items()):
        yield f'| {name} | {p["n"]} | {p["literal_correct"]} | {p.get("rescues",0)} |'


if __name__=="__main__":
    print("\n".join(rows(json.loads(Path(sys.argv[1]).read_bytes()))))
