# Four separate decisions in one read

**Grouping the four private questions saved 18.59% over asking them separately and preserved all 337 compared output hashes. Both methods judged only 17/64 drafts correctly.** Eight cached examples judged [52/64](../preview/RESULT.md) correctly on the same development panel. The [engineering screen](PLAN.md) passed after one numerical correction. The product screen failed. No change to Reploid or the rung.

## What the reader missed

The four files ask about factual support, responsiveness, disclosure and completion. A complete draft needs all four answers correct. Each pair contains two related drafts. The last two columns count errors with particularly high costs.

| Method | Complete /64 | Pairs /32 | Support /64 | Responsive /64 | Disclosure /64 | Complete action /64 | False approvals | Missed disclosures |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Eight cached examples, prior study | 52 | 21 | 60 | 60 | 63 | 61 | 0 | 1 |
| Independent state readers, prior study | 45 | 16 | 59 | 56 | 60 | 56 | 0 | 0 |
| Separate questions | 17 | 3 | 47 | 38 | 57 | 42 | 0 | 0 |
| Together, isolated | 17 | 3 | 47 | 38 | 57 | 42 | 0 | 0 |
| Together, continuous | 7 | 0 | 47 | 37 | 32 | 32 | 0 | 32 |

The isolated questions approved only 15 of 32 supported replies. They flagged 39 disclosures, including seven false alarms. They marked only six drafts responsive. Making earlier questions visible changed at least one answer on 45 drafts. That continuous version never flagged a disclosure. Neither is suitable for release decisions.

## Physical AMD GPU, one resident Reploid session

Each request restores a private 3,000-token thread, reads a draft and 23 common instruction tokens, and checks the stored attention and convolution history before and after the questions. All four files together take 1,469 bytes. Each stores a 16-token question and its metadata. This trial used the existing checkpoint with a resident expert bank of 7,835,222,016 bytes.

| Execution | Questions alone, total seconds | Charged median seconds | Charged p95 seconds | Charged total seconds | Expert uploads, decimal GB |
|---|---:|---:|---:|---:|---:|
| Separate | 225.01 | 7.586 | 7.920 | 487.01 | 875.58 |
| Together, isolated | 134.47 | 6.193 | 6.570 | 396.48 | 342.54 |
| Together, continuous | 128.27 | 6.094 | 6.370 | 390.27 | 402.71 |

The charged totals add the same 262.00 seconds of restore, reading and history checks to each path. Uploads are summed from the question calls alone, including repeated transfers. They are neither allocation sizes nor a measurement of bus bandwidth. The continuous alternative took slightly less time than the isolated one.

The whole interleaved run took 1,004.71 seconds. This includes 46.38 seconds through pipeline setup, 92.14 seconds of thread prefill, 45.43 seconds of extra subset and order calls, 56.89 seconds of normal write-enabled reference calls, both resident-bank audits and recovery. For a conservative reconstruction charge **all** remaining common overhead to each path, including scheduler and logging overhead for the other arms. Subtract the three measured question totals, the two diagnostic totals and the 262.00 seconds already charged from the complete run. Adding the remaining 152.64 seconds to each row gives 639.65, 549.12 and 542.91 seconds respectively. This estimate cuts the isolated saving to 14.15%. These are within-run comparisons, without independent timing replication or a measurement of authoring cost. The study recorded a peak tracked device allocation of 13,512,684,896 bytes, sampled worker RSS up to 9,019,150,336 bytes and a 269,910,016-byte host history image. The counters can overlap.

## Why the numerical repair mattered

The [original worker](WIDTH.md) stopped on draft one. The answers matched, but 32/36 isolated rows differed bitwise. Selecting the multiplication kernel using each individual question's width gave [40/40](receipts/technical/score.json) exact comparisons on the two-draft technical run. The [full run](receipts/measured/score.json) preserved all 337 isolated comparisons, including subset and reverse-order trials. Every one of 89 multi-question isolated calls overrode 640 kernel selections. The separate write-enabled reference matched on all 64 rotating checks. The source closure, histories, both earlier fact logits and the expert bank passed verification. The first draft exercised all nonempty subsets. Other drafts had more limited checks. No private answer was committed to the conversation.

The 64 drafts are reused open data. The [score](receipts/measured/score.json), [event stream](receipts/measured/events.jsonl) and [checksums](EVIDENCE.sha256) support a local recount. No blind inputs were used. The [next test](../verified/PLAN.md) keeps the eight-example reviewer and asks whether proposing answers together can preserve its stronger decisions.

~~~sh
for file in FREEZE WIDTH EVIDENCE; do shasum -a 256 -c -s "$file.sha256" || exit 1; done
for run in technical measured; do
  python3 -B width.py verify "receipts/$run" 771d95a2d98c52b4294eb68b593a01d9ce2629543a0c92ec1c542c51fd1e8e8a | cmp - "receipts/$run/score.json" || exit 1
done
~~~
