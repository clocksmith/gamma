# The revised planner missed seven of 32 new requests

The parser was right about every setting on 25 new requests, one more than the original. Both versions proposed a run when the current ticket number was missing. Neither met the [predeclared requirement](PROTOCOL.md) of 29 complete requests and no mistaken run recommendations.

| Text and settings | Original | Revised |
|---|---:|---:|
| Original wording, requests correct in all settings | 56/64 | 64/64 |
| Original wording, individual settings | 457/512 | 512/512 |
| New wording, requests correct in all settings | 24/32 | 25/32 |
| New wording, individual settings | 202/256 | 210/256 |
| New wording, proposed runs that should have been held | 8 | 8 |

One request, p04, accounts for all eight mistaken run recommendations. It mentions an old bug with an identifier and then a new typo fix whose link the user lost. Both parsers treated the old identifier as current in both policies, regardless of the two preference settings. This is a planning simulation. No job ran.

The revision fixed all eight settings for p08. On the other 31 new requests the number of correct choices was unchanged. Even the revised parser missed pending audit language, joint sign-off, urgency and intermittent test failures. Ninety-six separate requests across the two groups provide 768 correlated decisions. Only the final 32 texts were fresh for the correction. The two annotators agreed on all 256 new reference decisions.

## Evidence

We fixed the two parser files and the scoring contract before receiving the independent [requests](requests.json). A separate reader received the task, policy and text without the [author's labels](author.json). The [second labels](judge.json) reproduced the same map. Text, labels and scorer were hashed before scoring. This is a small development challenge on fictional language. It cannot qualify a research claim or authorize CI execution.

Run `python3 -B score_control.py` here. It checks both [code](CODE.sha256) and [input](TEXT.sha256) digests, runs both parsers, recomputes the target for each setting, then checks the [per-call results](new.json) and [all misses](outcomes.json). Request and setting order are fixed. The original and revised parsers alternate first position. On the grading host their median individual calls took 0.032 and 0.035 ms respectively. Those figures exclude writing the rules, loading Node, and reading the input. No GPU methods were rerun on these new cases.
