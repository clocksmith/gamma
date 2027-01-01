# Ranking improved while the generated functions failed

Changing the objective gave **0/8** correct Vale functions on the known development cases. The previous rank-four LoRA got 3/8. Four examples plus the policy got **8/8**. The revised adapter is ineligible. Adding the previously trained Cedar adapter in either order gave 0/16 complete joint programs. The two orders emitted identical sequences. All three configurations kept 15 of 16 factual answers with no additional losses.

[Freeze](PLAN.doc.jsonl) · [Detailed outcomes](TABLES.doc.jsonl) · [Second implementation](audit_decisions.py) · [Receipt](decision-verdict.json)

The fitting answers share most tokens. At 784 of 808 teacher-forced positions only one continuation was observed at that prefix. A trie that ignores the question gets 796 tokens right. The original LoRA got 799, including 15 of the 24 choices at shared forks. The revised loss placed additional weight on these decisions and on contrasting two records. The number of correctly ordered training pairs improved from 80 to 85 out of 96. Those pairs share sixteen reports. They cannot be treated as independent replicates.

At the 24 forks, hits stayed at 15 and mean full-vocabulary loss rose from 0.833 to 1.002 nats. The adapter also lost 68 previously correct nonbranch predictions on the fitting set. On the eight development jobs it got the one-missing behavior right on three, as before. It lost the both-present and both-missing cases on **every** report. Ranking possible answers at a shared prefix and generating an entire function gave different verdicts. The design combined two objective terms. It cannot isolate which term caused that difference.

Run `bash verify.sh` here to reconstruct the token summaries, adapter hash, per-request arithmetic results and decision gates. The original setup uses the [generation environment](../generation/REPLAY.doc.jsonl) with [the first workflow run](../workflows/FIT.doc.jsonl) completed. From that working directory with STUDY and MODEL set, run `bash "$STUDY/inkling_warp_v12/decisions/stage.sh"` and `bash decisions/start.sh --train`. It fits before any new generation. The CPU process never runs generated source. Both checks use restricted arithmetic expressions as data. Raw emitted token streams stay on the evaluation host.

The new 48-report case set remains closed. The later requirement for a failed external generator and a 15-point adapter rank gap precedes any new complex training. The current development task already has a perfect external control.
