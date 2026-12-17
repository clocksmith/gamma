North-star link: Can one local Inkling turn 16 pieces of user feedback in each of 20 jobs into a pair of short, portable instructions, then use those instructions during a chat while retaining the original conversation?
Headroom check: Keeping every example scored 128/160. The strongest observed exploratory combination got 141. Eight more would be 149/160. The 20 histories together hold 13,289 job tokens. At most 56 generated tokens per job use 1,120 before headers. A system that keeps quality with materially less memory would also be useful.

# Can Inkling teach itself a short rule?

**Ask the same model that answered the questions to infer what its owner meant.** Save one short condition for each of the two questions. Assess how correctly the assistant applies the conditions to later examples. Evidence on this development stream cannot qualify a method for Rung 3.

This is a different prediction problem from choosing an answer threshold. The [previous misses](../REGIME.md) say that changing final scores after a single uninformed reading lost much of what was gained. [Showing demonstrations before predicting](../CACHE.md) helped. Here the model can read the owner's earlier decisions and write an explanation that changes the next computation, with no person editing it. Human readability, privacy and portability are useful engineering properties. The proposal can also fail by dropping exceptions or inventing conditions.

## Teacher

* Freeze the writer before generation. Use only the first 320 labeled requests, with no access to the private conventions, later requests or their labels. Include all responses and confirmations. Isolate each job from the others. The model gets a task name, both questions and all 16 examples. It writes one continuation for each numbered condition starting with "Say Yes if". Both use the same checked teacher prefix, separately restored. No prediction on one question appears inside the other. No sampling, reranking, human repair or second attempt.
* Run an unscored two-job systems check on the first two job IDs and one 20-job write on Jupiter. The original thread must keep both fact answers, exact history and full score hashes. Require one scheduler lifetime, one model and unchanged expert digest. Keep the existing service up. Count the checks and every write. Stop the build on recovery failure or invalid runtime state. Store all errors.
* Limit output to 28 greedy predictions per question including termination. Stop at the first non-text token or token containing a line break, excluding that token. Keep capped conditions even if unfinished. Count empty fields. Record every unrestricted output, full logit hash, stop reason, token count, timing and memory sample. If five or more jobs have an empty condition, stop the learned-rule arm. A missing condition stays unspecified.
* Treat generated words as inert quoted data. Only benchmark text is used. No file can grant access, modify a service, execute a command or change the thread. A note may contain private details. The local allowlist and identity checks are separate from the file. The note and a caller's verified job definition go together. Price both, along with any retained examples used for revision. Cap the stored note at 1,024 bytes. The comparison retains the 60 s extra adaptation allowance per job and reports actual per-job violations, including the cost of reading examples again.

## Comparisons to freeze before reading new scores

Measure the 160 decisions with the original greedy binary grammar and order. No new feedback. Require both choices right. Keep the same two memory probes and repeated questions. Compare all alternatives across the full catalog.

1. **Written by Inkling.** Activate both learned conditions after the common thread and task header, as a user-supplied reminder. Compare with the base and [all examples](../CACHE.md). A speed or memory improvement only has meaning next to its quality and preparation price.
2. **Ordinary isolated work.** None of these fictional requests requires the original chat to decide. Let the application keep the chat intact and answer from a separate job context on the same checkpoint with all 16 examples. Measure quality directly. A single shared chat copy plus isolated histories would need about 3.20 GB of history buffers by length. Give this ordinary optimization full credit. Compare with the [shared implementation](../branch/PLAN.md).
3. **Short examples.** Keep the first observed instance of each distinct answer pair for a job, in order. No uncertainty threshold or selection from later scores. Give the examples the same task header and conversation as the learned rules. Include the [original retrieval](../PLAN.md) comparison.
4. Include the larger peer, matched adapters, written rules, confidence controls and stronger combinations in any decision to advance. Charge collection, preparation, portable storage, installed memory, verification, cold entry, switching, replies and recovery. Retain actual costs for every method even when it loses. Do not infer speed from file size.

If the notes cannot carry full-history quality, do not tune the wording on these requests. Examine what information each method discards. An isolated job can use ordinary code or a shorter base prompt whenever that is better. New, naturally sampled tasks and independently blinded evaluation and replay are required for a broader claim. Every prior reserve remains closed.

## Source

Use the [tokenizer pin and baseline worker](../inputs.py) with a new output root. The writer artifacts include fictional demonstrations from development. They contain no owner data.

```sh
python3 -B teach.py ../receipts/queues/cache.json "$TOKENIZER" new-inputs
python3 -B assemble.py "$CACHE" new-inputs new-test new-teacher
cmp new-test/transfer.sha256 practice.sha256
cmp new-teacher/transfer.sha256 teach.sha256
node test-writer.mjs new-test
node test-writer.mjs new-teacher
```
