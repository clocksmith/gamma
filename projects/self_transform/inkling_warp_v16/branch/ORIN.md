# Restoring a 394-byte lesson on Orin

**A resident Inkling rebuilt a deleted job from 394 bytes of private examples, recovered its exact original history, and restored both earlier facts in the starting conversation.** The small file did not make the first use cheap. This is an eight-request engineering check on the [open practice set](PLAN.md), without a quality comparison.

## Checked on a physical NVIDIA peer

The worker used WebGPU on Jetson Orin (Node 22.23.5, webgpu 0.6.2). Four feedback requests across two jobs produced two confirmations and two corrections. Two more requests were repeated after intervening work. All eight used one Reploid scheduler opening. The repeats matched the decisions, model score hashes, observations and routing records. The model used a 7,835,222,016-byte resident expert bank with a streamed complement. The bank digest matched before and after.

* The starting chat had 3,000 tokens. Its device-local digest and both probe answers with their full output hashes matched after feedback and again at exit. Different providers can give different starting digests.
* The two lesson files took 394 and 421 bytes. This is the history of user confirmations and corrections. The live snapshots occupied 334,692,352 bytes, or 341,236,140 bytes including typed token arrays and scratch at the feedback boundary. The decision reader has its own files. Hardware and process memory are separate from these totals.
* Removing the first job, reimporting its file and checking the rebuilt state took 29.56 s on this run. Reading and checking the file took 0.67 ms. The model spent 28.36 s reading the 100 tokens again. This illustrates why cold activation must be measured. Exclude all practice timings from comparisons.
* All tracked history buffers were released. Cleanup passed, and the guarded services remained active. No rollout, new benchmark cases or private evaluation data were involved.

## Replay and correction

The [original checker](check.py) stopped on the first ungraded row because it expected a negative answer to "was this corrected?" when no feedback existed. The frozen worker writes null there and false on an actual confirmation. The [corrected replay](correct.py) pins that checker by SHA-256 and changes this one expectation. It verified the original physical observations, files and trace without another run. Deliberately changing an ungraded row to false, erasing a correction, altering the reimport hash or claiming a retained buffer at exit caused four separate rejections.

The [receipt](orin-practice.zip) contains the trace, monitor, status, checksums and derived record. The original raw state vectors and private files stay local. Recheck the recorded decisions and accounting from the parent directory. Use fresh paths.

```sh
python3 -B records.py open branch/orin-practice.zip /new/orin
python3 -B branch/correct.py receipts /new/orin --smoke --out /new/recount.json
cmp /new/recount.json /new/orin/audit.json
```

The two-job check clears the engineering prerequisite for a full run. Only the planned same-device comparison can establish exact agreement with all the original AMD requests.
