# Changing only the selected experts produced no native programs

**All three selection-only fits scored 0/16 with 15/15 factual answers kept. A control that can also change the expert mixture scored 11/16 and kept 15/15.** This retires the specified selection-only family. The best seed fell below four native successes. No rule for a skill-compatible prefix or composed specialist follows from selection certificates alone.

[Decision and setup](SMALLFIT.md) · [Grades and costs](ROUTER-TABLE.md) · [Worker events](receipts/router01.jsonl) · [Control score](receipts/router01_logit1.score.json)

## What changed

The six selection trials all finished every answer. None produced a function accepted by the native grammar. Translation rescued five or six. The 3,160-byte version of seed two lost one translated success relative to its 12,328-byte source. Repeating the first full packet reproduced the token outputs, ordered expert choices and factual logit digest exactly. Every run returned the model and probes to their original digests. Retention during activation measures correct answers. It does not establish identical logits while active.

The pre-sigmoid control used 3,072 offsets on the very same visits and had the same storage cost as the FP32 selection table. Twelve functions parsed. Eleven passed every input. The remaining valid function, star, passed 22 of 324 pairs. The other four failures were boulder, cliff, signal and wagon. The attention control also failed star.

This single fit nearly reaches the 12/16 development criterion for a separate circuit family. It is a new lead, with two important differences. Its gradient includes an ordinary continuous path through mixture coefficients. Its optimizer uses a different step size. Its selection can change as well. The comparison does not isolate the effect of mixture weights on its own or overturn the [original disjoint fit decision](BREADTH-RESULT.md). Test the saved offsets with each path enabled separately before training another program.

The earlier [protected selection proof](FLEX-RESULT.md) applies to offsets outside the sigmoid. A changed mixture can break that proof even with identical selected IDs. Keep the [cache comparison](PREFIX.md) a numerical test. All data are development examples. Self-Transform remains at Rung 2.

Check ROUTER-RESULT.sha256 and dependencies. Run `python3 -B fit_report.py router01 router` to recount. One packet was executed twice. This is a within-worker repeat, with the grades computed on Mars.
