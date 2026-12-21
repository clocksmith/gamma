North-star link: GOALS asks for an adapter whose ability does not cost nearby skills before a function replaces it. This asks whether Swift rank 4, which passed on [240 fresh questions](RESULT.md), damages 60 questions on other abilities, at once and after a thought.
Headroom check: damage can only show where stock is right. If stock gets fewer than 4 right in an arm, that arm cannot show more than 3 net losses and is reported as uninformative.

# Does Swift rank 4 leave nearby abilities alone?

**Frozen 2026-12-20, before rank 4 answered any of these questions.** It is the next step the [plan](PLAN.md) names once rank 4 goes on.

**Questions.** The 60 [nearby questions](../../char/neighbors.py) on copying, JSON, sums, code and facts, 12 of each, in `neighbors.jsonl` (`5d35f82d…`). They were drawn for the character test and are the same file #7's stock run asks. They were never used to choose anything about Swift. The key (`c29f2179…`, in the character test's [private hashes](../../char/PRIVATE.sha256)) grades them with [char/grade.py](../../char/grade.py) (`c01d6f5b…`).

| Arm | Adapter | Thinking level | Positions | Answer tokens |
| --- | --- | --- | ---: | ---: |
| `near-111` | rank 4, every pass | 0, no thought | 512 | 160 |
| `near-think-111` | rank 4, every pass | 0.2 | 2,048 | 160 |
| stock `near`, `near-think` | none | the same | the same | the same |

**Stock comes from #7's run.** #7's stock run (`stock1`) asks these 60 questions in both arms with [ask.py](../../ceam/ask.py). [near.py](near.py) runs that same ask.py, decoder and installer byte for byte, so the two pair question by question. Only the loader differs: #7's does not read Swift's weight names, so rank 4 is read by the loader the 240-question run used (`swift/adapter.py`, `bb9a6b71…`), and each pair is named as ask.py's installer names the weight. Both installers add B @ A in float32, and the scale is 1. Every file the run uses is pinned in [NEAR.sha256](NEAR.sha256), and the validity check and grader in [NEAR-SCORE.sha256](NEAR-SCORE.sha256).

**The run counts only if** [near_valid.py](near_valid.py) passes: in each arm the two receipts agree on 14 inputs (model, tokenizer, torch, arm, thinking level, positions, answer tokens, count, questions, worker, decoder, switch, threads, lanes); stock has no adapter or mask and rank 4 has `614dac4a…` and `111`; each answers hash matches its own file; and the rows come in the same order with the same prompt hash, prompt length and thought room. Both `checks.json` files must hold their checks with no three-pass difference. Serving time, peak memory and CPU seconds are reported apart. ask.py stops if any matrix is not the same object after an arm. The receipt does not name the wrapper, loader or installer; [near.sh](near.sh) checks them against [NEAR.sha256](NEAR.sha256) before it starts.

**Rule.** Rank 4 leaves nearby abilities alone if it loses at most 3 net against stock in each arm. This is #7's rule 4 and the character test's.

**Reported apart.** Gains and losses by kind; strict format; answers cut off; in `near-think`, decode steps and thought tokens beside stock's, which shows whether the saving carries over to other questions. Twelve a kind are too few for a percentage, so kinds are counts.

**If it fails,** rank 4's saving costs nearby skills, and the result says so. **Either way,** rank 4 is not taken apart or fitted on the job questions next. A reviewer asked on 2026-12-20 that localizing Swift wait for a usefulness check on separately authored questions where stock is not at the ceiling. Those questions would also include thinking level 0.1, pushes above 20 and the shorter prompt as rivals.

**Changed before grading, 2026-12-20.** While rank 4's run was going and before any of its answers was graded or read, a reviewer showed that the condition as first written, "differs only in the adapter and the mask", would reject every valid run, since answers, times and memory always differ. near_valid.py now states it field by field, and adds the per-row checks. A second reviewer asked that both runs' `checks.json` be kept. The rule and the questions did not change. Stock at once gets none of the copies or sums right, so at once those 24 cannot show a loss; after a thought stock gets all 60, so that arm is the stronger damage check.

**Limits.** The builder wrote the question maker and holds the key. Stock's answers come from another process running the same files on the same batches in the same order. Thinking runs only at level 0.2.
