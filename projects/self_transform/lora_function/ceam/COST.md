North-star link: the owner's bar, relayed on 2026-12-20, counts a #7 replacement only if it matches stock thinking at lower total cost, or beats it at comparable cost, without hurting nearby abilities. Blocks 6 to 17 of adapter 7 [keep the gain at once and leave the thought alone](RESULT.md). The claim left is a cheaper thought.
Headroom check: stock after a thought gets 40 of 40 ledgers in 30,451 decode steps, 29,715 of them in the thought. Accuracy has no room, so cost is the only room. With blocks 6 to 17 in, the nearby thoughts took 13.5% fewer steps, with every answer right.

# Does Inkling think more cheaply on a ledger with blocks 6 to 17 in?

**Frozen 2026-12-21, before any of these runs.** This is a screen on the 40 development ledgers, whose key the builder has read. It decides only whether the cost claim earns a fresh test; it is not that test. It is #7's last gate, as the [regime audit](../AUDIT.md) set.

**Arms, all on the 40 short ledgers, with 3,072 positions and 96 answer tokens.**

| Arm | Model | Thinking level | Request |
| --- | --- | --- | --- |
| `stock-think` | stock | 0.2 | as before |
| `core-think` | blocks 6 to 17 of adapter 7, 60 matrices | 0.2 | as before |
| `stock-0.1` | stock | 0.1 | as before |
| `stock-brief` | stock | 0.2 | ends with "Think in under 30 words.", the sentence of the [brief screen](../../brief/RESULT.md) |
| `fewshot` | stock | 0, at once | two solved ledgers first, each with its correct reply |

`stock-think` is run again so that its serving seconds come from the same hours as `core-think`. It must give stock1's locked thinking replies on all 40; if it does not, that is reported first. The two solved ledgers come from a fresh draw by [make.py](make.py) with a new private seed. [shots.py](shots.py) takes the draw's first ledger with an answer and its first without, in file order, into [shots.jsonl](shots.jsonl). The longest few-shot prompt is 2,747 tokens.

**Runner.** [cost.py](../cost.py) loads the model once. For each batch of 12, every arm in the process answers in turn, and the order turns by one each batch, so no arm always goes first. Blocks 6 to 17 go in before `core-think`'s batch and come out after it, and the install and removal count in its serving seconds. After every batch, each stored tensor must be the one loaded. Two processes run on Jupiter, one after the other:

- `costA`: `stock-think` and `core-think`, alternating;
- `costB`, once `costA` has ended: `stock-0.1`, `stock-brief` and `fewshot`, alternating.

No other run of ours shares Jupiter with `costA`. Each thought has room for 3,072 positions less the prompt, 96 answer tokens and 6 format tokens: 2,045 to 2,087 for these prompts, where stock's thoughts so far took 438 to 1,470. A thought that fills its room is closed there and counts as it stands.

**Read as fixed now** by [cost_read.py](cost_read.py), committed with this plan.

- An arm **keeps the answers** if it gets 38 or more of 40 right, with at most 2 net losses to `stock-think`.
- `core-think` **thinks less** than another arm if both hold:
  - it takes fewer decode steps in total;
  - over 10,000 resamples of the 16 twin pairs and 8 single ledgers, the middle 95% of the mean step gap per ledger lies below zero.
- **Pass** needs all three:
  - `core-think` keeps the answers;
  - it thinks less than `stock-think`, in fewer serving seconds within `costA`;
  - it thinks less than every rival, `stock-0.1` or `stock-brief`, that also keeps the answers.

  Then a fresh draw from the author's own generator ([ekns/ceam-v12-benchmark](https://huggingface.co/datasets/ekns/ceam-v12-benchmark), Apache-2.0), with a seed no one has published, tests the claim in its own frozen plan. That plan must first:
  - show no overlap with the author's training split;
  - check the reader beyond 3,072 positions, since the author's ledgers run about 3,000 tokens before any thought.
- **Fail:** a replacement for #7 has no claim under the owner's bar. #7 stops as a G4 target, it counts as G4's second miss, and the owner gets one line. The next target is chosen by the audit's first rule: stock's thinking headroom is screened first, on #5 or #3.
- **`fewshot`:** if two solved ledgers bring stock at once to 28 or more, the gain at once is within the prompt's reach and is practice, like Hemlock. This is reported either way and does not gate the cost claim.

**Reported apart.** For every arm:
- right answers, right letters, the 32 with an answer, the 8 without, and readable pairs;
- thoughts opened and closed, thought tokens and decode steps;
- serving seconds, and the seconds spent installing and removing.

If `core-think` opens a thought on fewer than 30 of the 40 ledgers, that is reported as the part stopping the thought on ledgers.

**Rivals not run.** Few-shot stock after a thought; thought caps, since the brief screen found a 64-token cap lost 92 of 240; and a larger general model. Seconds are matched only within a process, so a rival is compared with `core-think` on decode steps.

**Changed 2026-12-21, after `costA` started and before any answer existed.** A reviewer pointed out that a second process beside `costA` would confound its matched seconds. `costB` had started and was stopped before its first batch, and now runs after `costA`. The room and cut-off rule above were written down at the same reviewer's request. A second reviewer then pointed out two more things. First, `stock-think` went first in every batch. Second, the reader could pass `core-think` before the rivals had run. `costA` was stopped before its first answer and started again with the turning order. The reader now passes nothing until both runs are in and `stock-think` has given stock1's 40 locked replies. Later, while `costA` ran and before any answer was read, the reader was changed in two more ways, as that reviewer asked for the #3 reader. It compares serving time in nanoseconds, not rounded seconds, and it refuses a file with a repeated id.

**Stopped 2026-12-21, after the verdict.** `core-think` did not keep the answers, so no rival could make it pass. `costB` was stopped after 24, 24 and 36 of 40 ledgers to free Jupiter for the next target. Its answers are locked and not graded.

**Runs.** Every answer is hashed and pushed before any is graded. [COST.sha256](COST.sha256) pins the runner, the worker files, the questions, the solved ledgers and the adapter, and the launcher checks them before it starts.
