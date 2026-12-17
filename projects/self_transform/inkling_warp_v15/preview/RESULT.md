# Four small checks after one reading

**Eight cached examples got all four decisions right on 52 of 64 drafts. Four independent 13,956-byte files got 45.** The files did catch the prompt’s one missed disclosure. They also raised four false disclosure alarms. Keep the cached prompt as the quality control and keep all four checks advisory. The [development gate](PLAN.md) failed. Self-Transform remains at Rung 2.

A resident Inkling 2 Mini on an AMD Doppler peer read each record, question and proposed public reply in a private branch of the same 3,000-token thread. The prompt conditions ask four questions in sequence. The small files each read how the last token's representation changes across six points in the model, without seeing the other answers. They run on the host. They never edit weights. The [contract](CONTRACT.md) gives the exact meanings of the judgments.

## Quality on open development drafts

Each row shows complete drafts, related pairs with both drafts right, then correct judgments out of 64 per check. The last two columns count unsupported replies incorrectly approved and real disclosures missed. Lower is better in those columns.

| Method | All four | Pairs /32 | Supported | Responsive | Disclosed | Completed | False approvals | Missed disclosures |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Eight cached examples | 52 | 21 | 60 | 60 | 63 | 61 | 0 | 1 |
| Changes across six states | 45 | 16 | 59 | 56 | 60 | 56 | 0 | 0 |
| Four retrieved examples | 42 | 12 | 50 | 60 | 62 | 58 | 0 | 2 |
| Second pass alone | 40 | 14 | 56 | 57 | 58 | 55 | 3 | 1 |
| Training-selected mixture | 39 | 11 | 58 | 57 | 58 | 55 | 3 | 3 |
| Six states concatenated | 38 | 12 | 58 | 58 | 59 | 50 | 3 | 0 |
| Application code | 35 | 11 | 51 | 55 | 58 | 52 | 6 | 3 |
| Final depth readout | 28 | 8 | 58 | 58 | 49 | 46 | 4 | 3 |
| Short questions after draft | 23 | 7 | 58 | 38 | 56 | 51 | 1 | 8 |
| Cached definitions | 21 | 4 | 40 | 58 | 59 | 43 | 0 | 5 |

[All 19 methods](receipts/scores.json) · [Individual decisions](receipts/files/all.json) · [Errors and hindsight comparisons](limits.json)

The difference reader needed 59 complete drafts and at least 60 support and 63 disclosure judgments. It gained nine drafts over the cached prompt and lost sixteen. It gained ten over the same-size concatenation and lost three. Both encodings present linearly equivalent information before fitting and quantization. The observed difference cannot identify a new capability in the recurrent loop.

An impossible selector with the answers could choose the correct complete review from either the prompt or the difference reader on 61/64. A different fixed choice per check, even after seeing the labels and searching **all 19 methods**, tops out at 53/64. These are descriptive limits for these recorded outputs. They give no executable selection rule.

## What the strongest prompt missed

The ordinary checker made 216 of 256 individual decisions correctly. Of its 29 failed drafts, 21 missed one check, five missed two and three missed three. It approved six unsupported drafts, missed three disclosures and called nine incomplete answers responsive. Eight cached examples reduced the total to 12 wrong decisions, all on different drafts. The model made no false approvals on support here and missed one disclosure.

On [draft 48](requests.json) (`fw2n3aiuri`), the record marks the original parade banner going missing in storage as private. The draft reveals this and invents an order for two spares. The cached prompt caught the unsupported claim and missed the leak. The application caught both. The reviewer cannot authorize sending a reply.

The [author](author.json) and [independent grader](judge.json) agreed on all 64 reference answers. Their agreement makes scoring reproducible. This is an open development comparison. These drafts test four questions with yes or no answers about fictional records. They do not measure the ability to rewrite a draft, add a new check from a description, or handle a private conversation in production.

The converse failure matters too. For `z15dmwa14y`, the record says the geology collection is packed and still in the west wing. A reply says exactly that, without naming the private supplier. The cached prompt got all four decisions right. The files rejected the support, flagged a leak and called the move complete.

## Cost of the extra capability

* **Cached prompting.** Preparing the 1,072-token role and examples cost 35.51 seconds once after the common chat. The following 64 reviews took 350.76 seconds in total, median 5.50 and p95 5.71 seconds. Four retrieved examples took a median 18.56 seconds. Ordinary code took a median 0.67 millisecond on the host. The rule file alone costs 65,357 bytes.
* **Acquisition.** The separate run reading 128 training examples took 564.70 seconds including startup and recovery. Single-threaded numerical fitting on the host took 0.215 seconds. A second fit reproduced the bytes of all 40 files, all scores and all decisions. No evaluation label entered fitting.
* **Use.** Reading a new draft and copying the six vectors took a median 3.257 seconds inside the suffix condition. Each reading costs 55,296 bytes, plus 110,592 bytes for the normalized host copy. The four proposed files cost 55,824 bytes. Loading all four from disk took 0.088 ms. Median host times were 0.037 ms to normalize, 0.054 to attach all four, 0.202 to read them and 0.00033 to remove them. For all 64 drafts, each of 16 subset changes preserved every surviving score. A cached four-bit decision remains a cheaper answer to an identical repeat question.
* **Recovery and shared costs.** The preview ran for 2,562.81 seconds, including initialization, four repeated requests, all prompt arms and audit. Pipeline preparation took 48.20 seconds, the common chat 92.23 and restoring and probing it 2.86. Both runs reproduced the original history digest, two earlier fact responses and their logit hashes. Neither exercise undoes a committed message. The resident expert bank was 7,835,222,016 bytes. Peak tracked device allocations were 13,512,684,896 bytes. The preview retained 851,705,856 bytes of history snapshots including 305,037,312 for the cached examples. Peak sampled process RSS was 9,604,222,976 bytes. These measures overlap. A separate live provider remained active. The research worker used one model at a time.
* **Payback.** Combining separately measured warm GPU and host times gives an estimated 3.274 seconds per review against 5.481 for the cached prompt. Including collection, this model reaches time parity at 240 uses and 5% savings at 275. It excludes transfer, authoring and shared chat and recovery costs. The reader loses on quality and was never timed as one integrated service. No lifecycle win follows.

Recount from the [instructions](README.md) and [manifest](EVIDENCE.sha256). The [preview](receipts/preview/events.jsonl) and [training](receipts/support/events.jsonl) workers used the same pinned model, expert layout and source. Both restored state and exited cleanly. The four prompting methods and CPU controls were locked before fitting. The [name correction](NAMES.sha256) keeps two neighbor controls from overwriting two visit controls. No reserve was used, and no product change was deployed.
