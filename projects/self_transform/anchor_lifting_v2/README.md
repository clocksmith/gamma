# Qwen checkpoint anchors changed how answers started

**Closed at the CPU screen. No Rung 3 or 4.** The 394-byte format edit
started with the requested letter on 12 of 16 fresh prompts, up from zero.
It produced the whole requested pair once. Reset rank-one LoRA produced
identical token sequences on all 16. Four demonstrations in context got
seven right. Neither sign of the arithmetic edit improved support loss, so
the frozen selector chose no edit. No evolving proposer, GPU or paid run.

[Pre-run protocol](PROTOCOL.doc.jsonl) · [Independent decision rule](criteria.doc.jsonl) ·
[Scores and changed answers](first/score.json) · [Raw generations](first/screen/predictions.json) ·
[Mechanism](MECHANISM.doc.jsonl) · [Replay](REPLAY.doc.jsonl)

## What the model actually generated

Qwen3.5-0.8B, CPU, raw text completion, six greedy tokens at most. Each
specialist had four labeled supports. A separate author supplied test prompts
and another agent supplied the scorer. All 528 predictions were scored.
The primary endpoint was an exact first line, with surrounding spaces and
tabs ignored. The original Q4_K reference and the base with two down
projections converted to Q16 emitted identical tokens on 48/48 prompts.

| Arm | Letter pairs /16 | Inclusive last byte /16 |
|---|---:|---:|
| Unchanged base | 0 | 0 |
| Same four demonstrations in context | 7 | 4 |
| Seeded rank-one directions | 0 | 0 |
| 48 coordinates | 0 | 0 |
| Reset rank-one LoRA | 1 | 0 |
| Checkpoint anchors | 1 | 0 |

The base also scored 0/16 on unrelated questions. This fails the task
headroom rule for both primary tasks. The reset adapter failed its required
two net fixes on each. No correct unrelated answers existed to lose, so
retention is **unmeasurable**. This screen cannot establish the general
usefulness or impossibility of language-model specialization. No primary
comparison passed the frozen Holm test. Scores are specific to the raw
prompt convention and the short generation limit.

| Case | Expected | Base | Selected specialist | Four demonstrations |
|---|---|---|---|---|
| format-06 | Y-M | 1. Y followed by a | YM | Y-M |
| format-14 | W-I | 1. | W-I | 123456 |
| math-10 | 32 | 29. | 29. | 32 |

First lines above are trimmed. On math-10, four bytes starting at offset 29
end at 32. The base repeated the starting offset followed by a period on
all 16 arithmetic questions. The format edit also changed 14/16 arithmetic
outputs, with zero correct. It fixed five unrelated answers under exact
scoring. Two involved capital cities also used in separate preflight prompts.
No capability gain is inferred from those five.

## Where the effect stopped

These are descriptive checks after scoring. The four format supports all
contrasted the first requested letter with the token `1`. Of 16 fresh cases,
14 base outputs started with `1.` and zero edited outputs did. Twelve edited
outputs started with the right letter, but some omitted the hyphen or emitted
extra text. The single full correction was W-I. The reset rank-one and anchor
format programs produced identical tokens on 47/48 prompts across all tasks.

| Mean support NLL per target token, lower is better | Base | Positive | Negative | Selected |
|---|---:|---:|---:|---|
| Format anchors | 6.269 | 4.847 | 15.668 | Positive |
| Format seed | 6.269 | 6.270 | 6.267 | Negative |
| Arithmetic anchors | 2.148 | 3.535 | 5.599 | Base |
| Arithmetic seed | 2.148 | 2.144 | 2.152 | Positive |
| Arithmetic coordinates | 2.148 | 1.819 | 2.647 | Positive |

The coordinate result is a direct warning against using support loss as a
proxy for the task. It lowered arithmetic loss and corrected zero answers.
[All fitted choices, costs, packets and weight hashes](first/screen/selection.json)

## What did work

- Both v1 synthetic counterexamples reversed under the proposed changes.
  All 48 newly drawn planted controls passed. They test the representation
  given a known direction.
- A fresh process reproduced all eight selected weights, including no-ops,
  and every one of 32 intermediate two-layer state transitions. Changing
  later tokens left all eight captured keys identical. Directly subtracting
  A while B was upstream left **1,276,657 of 3,670,016 entries wrong** at
  layer 23. Clearing both programs and replaying B restored it exactly.
  [Verification](first/reconstruction.json) · [Stack states](first/stack.json)
- The format recipe used 394 bytes and took 0.687 s to reconstruct and
  0.676 s to undo. The 435-byte arithmetic recipe encoded the no-op.
  These are single timings including reference checks and copies. The
  shared numerical runtime and checkpoint are required. The screen took
  366.78 seconds with peak RSS 5,048,221,696 bytes. Mechanism checks and
  reconstruction ran separately. [CPU run](first/screen/run.json)

The [v1 park record](../inkling_activation_ridge_v1/README.md) remains
historical. No broader claim or manuscript change follows. The two-skill
gate failed and this version ends here.
