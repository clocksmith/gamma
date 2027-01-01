# An immediate-action gate can reject a valid next token

We loaded the published [rank-32 AntiLoop adapter](https://huggingface.co/Chris0105/Inkling-2-Mini-AntiLoop-LoRA/tree/a530cd43104fd80b6759d48cd582a4430c3810ee) on all 120 target attention matrices of Inkling 2 Mini. The [frozen question](PLAN.doc.jsonl) asked for a direct call during progress or a text reply during a stall. It allowed neither thinking nor a delayed action. Every tool and history was fictional. No command was executed.

**The positive control failed.** The base gave three immediate correct actions out of 24. The adapted model gave zero. In the remaining 21 and 24 cases respectively the winning token was 200008, the start of thinking in the pinned tokenizer. We stopped the comparison before the output-projection ablation and every learned replacement. No conclusion about those edits or about eventual actions follows from this test. The model’s prefix and attention grid replayed exactly. [See every first decision and timing](TABLES.doc.jsonl).

**We investigated the scoring rule after seeing those results.** Rendering all histories with the pinned [template](https://huggingface.co/thinkingmachines/Inkling-2-Mini/blob/5703cc202c340ac1bfcaa761345d5fd4cfc1d21c/chat_template.jinja) and `reasoning_effort="none"` matched the input bytes through the feedback. Our decision prefix adds the assistant marker, the first token of the prospective reply. The complete requested invocation matched the template with the next turn appended. The effort instruction does not mask any logits in our greedy CPU implementation.

Both models assigned the action a higher advantage over text during progress than during a stall in all 12 matched histories. A retrospective constraint allowing only these two first tokens changes the question. The remaining command tokens still have all 200,058 competitors. Exact matches are testable using the stored prefix scores, stopping at the first mismatch. No text explanation was generated or scored.

| Two allowed starts | Right first decisions | Whole commands or text start | Both in pair | Retried a stall | Missed progress |
|---|---:|---:|---:|---:|---:|
| Base | 18/24 | 18/24 | 6/12 | 6 | 0 |
| Full published adapter | 19/24 | 18/24 | 6/12 | 0 | 6 |

The teacher stops on five advancing histories and fails a later command token on 09b. It removes all six false retries at the cost of six missed continuations. Both models fall short of reading the designated status field directly. The revised diagnostic does not reopen the gate. The separate [numerical recovery experiment](../native_live/PLAN.doc.jsonl) checks fidelity to the full release regardless of this result.

[Replay](REPLAY.doc.jsonl) · [Input template audit](template.json) · [Two permitted starts](conditional.json) · [Original verdict](observed/verdict.json)
