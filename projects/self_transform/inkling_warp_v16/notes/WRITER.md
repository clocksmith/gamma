# Inkling wrote a guide for every job

**Inkling wrote 40 nonempty conditions from the 320 earlier corrections and confirmations. The length limit stopped 37 of them.** Each of the 20 jobs came in under the 60-second writing allowance. The [job inputs](teach.py) excluded all 160 later items, their labels and the owner's private definition. These observations establish the cost of making the guides. Their usefulness still needs a comparison on the later requests.

The [writing rule](PLAN.md) and [comparisons](COMPARE.md) preceded generation. In one private Reploid session on Jupiter, one resident Inkling 2 Mini first read a 3,000-token conversation. It then read each job's 16 labeled items in isolation and wrote one short continuation for each question. Both began from the same restored examples. The [trial](writer-practice.zip) and [full run](writer-full.zip) produced identical guide files for their two common jobs.

| Observation | Full run |
| --- | ---: |
| Teacher input across jobs, including both questions | 14,509 tokens |
| Greedy choices / saved tokens | 1,111 / 1,108 |
| Files including the task and model identities | 12,048 B total, 568 to 634 B each |
| Writing per job, minimum / median / maximum | 35.49 / 38.52 / 40.89 s |
| Writing all 20, including repeated reading | 763.38 s |
| Load / initial conversation / final restore and probes | 46.40 / 92.30 / 2.90 s |
| Whole worker, including checks | 914.42 s |
| Tracked device peak / sampled host RSS peak | 13.51 / 9.16 GB |
| Snapshot high water | 410,583,040 B |

The host and device figures can overlap on this machine. The existing provider's GPU counter advanced during job 05. Keep that observation and its full time. The original conversation signature, both probes including their scores, and the resident expert bank digest matched at release. This covers advice on temporary branches of one fixed conversation. No generated advice was committed into the chat.

The job reminders and headers occupy 2,119 input tokens together. The same headers and the first example of each answer pair take 3,752. With all corrected examples they take 13,289. These totals exclude the shared 62-token role and original chat. Any gain from less reading must pay for learning the guide, the original collection, the remaining inputs, checks and recovery. A reminder may repeat details from an example. Treat it as private data.

## Before scoring

Keep the cutoffs even when the model stopped in mid-sentence. No condition was empty. The [trial input](note01.sha256) and [full input](note02.sha256) bind the exact resulting text, original worker sources and guard before any of those predictions. Quoted conditions are data and have no authority to grant access or perform actions.

Run from the study directory with the [original tokenizer](../inputs.py), the [ordinary cache worker](../PLAN.md) in `$CACHE` and [shared worker](../branch/PLAN.md) in `$SHARED`. Use fresh output paths. The public checks reconstruct all 20 files from the retained token records.

```sh
shasum -a 256 -c -s notes/WRITER.sha256
python3 -B notes/teach.py receipts/queues/cache.json "$TOKENIZER" teacher-in
python3 -B records.py open notes/writer-practice.zip guide-trial
python3 -B records.py open notes/writer-full.zip guide-full
python3 -B notes/check_writer.py guide-trial teacher-in/practice.json "$TOKENIZER" trial.json --public
python3 -B notes/check_writer.py guide-full teacher-in/teach.json "$TOKENIZER" full.json --public
cmp trial.json guide-trial/audit.json
cmp full.json guide-full/audit.json
python3 -B notes/serve.py notes "$CACHE" "$SHARED" "$TOKENIZER" guide01 guide02 --writer guide-full teacher-in/teach.json --public
cmp guide01/transfer.sha256 notes/note01.sha256
cmp guide02/transfer.sha256 notes/note02.sha256
node notes/test-serve.mjs guide01 guide02
```
