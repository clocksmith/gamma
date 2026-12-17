# The chat survived every turn and both removals

**One resident Inkling used 20 portable lessons across 30 accepted turns. All 40 job answers matched their isolated counterparts. Thirty were correct.** Removing the lessons and replaying only the visible text reproduced the recorded conversation state at all 30 boundaries. This demonstrates isolation during a growing conversation. It does not establish a competitive advantage.

[Original plan](PLAN.md) · [Practice run](chat-practice.zip) · [Jupiter WebGPU record](chat-full.zip) · [Grading by turn](visible.json) · [Isolated decisions](../notes/ISOLATED.md)

## What happened on the device

A single private Reploid scheduler admitted the entire session on one physical GPU. The owner explicitly selected the jobs and gave each a self-contained item. Each job had 16 examples in its own file. The worker loaded each history on first use. It computed the answers separately, then added the visible question and answers together to the chat. None of the teaching examples or job states entered the conversation. The model made no tool calls.

The thread grew from 3,000 to 5,836 tokens. In each of the first 20 turns the owner requested one job. The next ten turns each requested two different jobs. Every match includes raw scores, full logit hashes and expert order. Each individual job needed both of its decisions right. A pair needed all four.

| Development subset | Answers identical to isolated | Correct jobs | All jobs right on the turn |
| --- | ---: | ---: | ---: |
| Single jobs on first use | 20/20 | 18/20 | 18/20 |
| Two active jobs | 20/20 | 12/20 | 5/10 |
| Whole conversation | 40/40 | 30/40 | 23/30 |

The two rounds used different items. The second round also got 12/20 when each job ran alone. The difference between rounds cannot be credited to mixing jobs. The quality count is a supplemental recount of the first two later rounds of the original 160 development requests. There are no new test labels. The [state verifier](grade.py) uses no answer key.

## Cancellation, removal and fresh replay

On the first and last paired turns, cancellation followed the first decision of the second job. Neither interruption added text. The saved state and all four probe hashes matched before and after each interruption. Removing the first job on the first pair and the second on the last blocked each combined request. The surviving job kept the same answer. Reinstalling the removed lesson recovered the full pair exactly. Those interventions covered two pairs.

After the final accepted turn, the worker removed every active lesson. The chat kept both original choices (`unit`, `local`) and the early and late preferences (`compact`, `blue`). Starting from empty state on that checkpoint, replay of the original conversation and all visible turns without jobs gave the same state digests throughout and the same four final probe hashes. Restoring the original starting state separately recovered its two probe hashes. The expert bank passed both audits. The worker freed the job histories and chat snapshots.

Identical input blocks and token boundaries matter here. This does not prove uniform behavior across arbitrary batching, machines, position encodings or earlier facts. A voice or application client must supply the selected items. This design cannot fuse two policies into one generated passage, retract a sent message or infer a missing reference to prior conversation.

## Costs on Jupiter

The original feedback collection took [1,075.44 seconds](../CACHE.md) including 320 answers. The two-job practice is excluded. The main run started with portable lessons already available. It took 748.30 seconds including model startup, cancellation, verification and full replay. The individual rows below overlap and should not be summed.

| Measurement | Result |
| --- | ---: |
| Model startup / initial conversation | 50.37 / 61.32 s |
| Initial job activations, included in first answers | 293.81 s for 20 |
| First single job, median through decision / through chat commit | 15.920 / 18.037 s |
| Already active pair, median through decision / through chat commit | 2.261 / 5.925 s |
| 30 accepted turns, total decision / chat commit | 339.33 / 80.50 s |
| First / last cancellation with probes | 8.72 / 9.04 s |
| Revoke and reject combined request | 1.00 / 0.92 ms |
| Run remaining job | 1.33 / 1.44 s |
| Cold reinstallation including both answers and chat verification | 17.81 / 17.74 s |
| Remove all and check / full visible replay / original root check | 7.27 / 138.42 / 2.00 s |
| Files for all 20 jobs, including identity fields and checksums | 35,027 bytes |
| Active job histories including token arrays | 2,933,254,148 bytes |
| High point of chat snapshot buffers and token arrays | 847,168,224 bytes |
| Additional final replay image after removing the jobs | 362,840,064 bytes |
| Peak tracked device / sampled process RSS | 21.24 / 4.44 GB |

Approval digests are held externally (20 SHA-256 values, 640 binary bytes). The application also needs definitions, model and role identity, and a trusted caller. The job files include the original examples. They are private data. Device and host memory may overlap. No accepted turn overlapped a recorded advance of the provider activity counter. The isolated and chat trials used different expert placements. Their numerical comparison is about answers. The two types of chat request also have different costs and workloads.

## Recheck

Build the two workers as in [the plan](PLAN.md). Start at the parent directory with fresh paths and the [development key](../rebuild_open.py).

```sh
shasum -a 256 -c -s chat/RESULT.sha256
python3 -B records.py open chat/chat-practice.zip small
python3 -B records.py open chat/chat-full.zip full
python3 -B chat/grade.py small trial/inputs.json notes/own-practice.zip small.json
python3 -B chat/grade.py full session/inputs.json notes/own-full.zip full.json
cmp small.json small/audit.json
cmp full.json full/audit.json
python3 -B chat/visible.py chat/chat-full.zip "$TRUTH" answers.json
cmp answers.json chat/visible.json
```
