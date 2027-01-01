# Inkling 2 Mini edits tied fixed search on parity

**Development only. Stopped before test inference. Neither Rung 3 nor Rung 4.** The dense adapter qualified for parity. The other task had only one base error, making the required three additional correct answers impossible. No new tasks, larger search or B versus C comparison followed.

## What ran

Jupiter executed the frozen Inkling 2 Mini text checkpoint on CPU. All [282 shard hashes](receipt/verified.json) matched, covering 18,884,907,168 bytes. This research implementation ran all 48 layer applications, including the packed experts and recurrent messages. Its [Paris smoke](receipt/smoke.log) matched the three previously recorded greedy tokens 152717, 13 and 68014 from the Doppler run (Jupiter mechanism receipt SHA-256 `02b615e9f62599a707ea9f032d7f4e0b1225dabd7c6f9b1f790bf40e2d0113e5`). That short check leaves broader runtime parity unverified.

The [protocol](PROTOCOL.doc.jsonl) compares two leading-space tokens, Yes and No, following raw text such as `250 even?` or `250<500?`. Both tasks use the same two output rows. Each prompt passed through the full backbone once. The last hidden state was reused to evaluate candidate changes to a working copy of those two BF16 rows. This is a forced-choice output-head experiment. It does not establish free-generation improvements, reasoning changes inside the model or a new self-modification method.

## Outcomes on the 24 validation numbers

Each arm used 64 support numbers with both questions, four validation calls per skill and a 30 CPU-second limit per skill. Validation used different numerals with disjoint tens digits. This split also selected the programs, so these gains are exploratory.

| Target | Untouched | Fixed ranking | Reversible reranking | Dense adapter |
|---|---:|---:|---:|---:|
| Even number | 15/24 | 20/24 | 20/24 | 22/24 |
| Below 500 | 23/24 | 23/24 | 23/24 | 24/24 |

- The parity program corrected 250, 452, 453, 545, 647 and 658. It broke 457. Fixed ranking corrected 254 in place of 647. The dense adapter corrected all nine base errors and introduced two. The program recovered five of seven net corrections. On the other task it corrected 254 and broke 555.
- The below-500 program fixed 254 and broke 555. Fixed ranking did the same. Both improved parity by one without a new parity error. The dense adapter corrected the only threshold error and preserved parity. Neither the ≥20% base error requirement nor the ≥12.5-point adapter lift was met for threshold comparison.
- Each sparse program used 48 additions or pairs of additions, 200 bytes including header and addresses. The parity packet used 48 paired moves, the threshold packet 43. Restricting the menu to exactly representable ±1/64 steps made byte-for-byte rewind possible on these rows. All intermediate states and the base were compared with audit copies. This is no guarantee for arbitrary BF16 additions. The Python verifier stores these copies and provides no memory or latency advantage measurement.
- Actual CPU seconds for selection on parity / threshold were 1.259 / 1.237 for reranking, 1.261 / 1.222 for fixed and 0.454 / 0.115 for the dense adapter. The shared feature pass took 147.98 s for support and 55.65 s for validation, excluding load. No paid compute or GPU.

[All validation decisions](receipt/validation/rows.json) · [Independent scorer results](receipt/validation/score.json) · [Candidates, packets and step hashes](receipt/validation/selection.json) · [CPU replay](REPLAY.doc.jsonl).

The [freeze](FREEZE.sha256) at `709c6e1a2228bb3371517517eccaa24e605c4b6a` preceded selection. Development feature extraction began under [its own hash manifest](FEATURES.sha256) while the selector was being implemented. The test file was authored separately and committed on the Mac. Jupiter held only its checksum at the stop. The [validation lock](receipt/validation/lock.json) is `a6f020dd08bc2c9c693fbf9186b58600b713ed718049d400a714fd342d2086ad`. No test result exists.
