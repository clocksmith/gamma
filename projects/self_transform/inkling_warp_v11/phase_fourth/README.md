# A fourth public Inkling adapter passes the gross size check

The fourth adapter, [number 9 in the public list](../peft_check/pins.json), needs **21,607,356 bytes** after lossless compression of the 30,867,456 numerical bytes. The recovered byte digest matches the input. All 24 additional relative-position projection hashes agree with the earlier checkpoint measure after converting them with that experiment's fixed rule. This also registers their unaltered BF16 and converted binary16 hashes.

| Charge | Bytes |
|---|---:|
| Three previous frames | 49,893,544 |
| Additional frame | 21,607,356 |
| All four | 71,500,900 |
| 4,080 local headers | 542,640 |
| Total before undo information | 72,043,540 |
| At most one bit per weight over 644,087,808 weights | 80,510,976 |
| Maximum left for interval losses and exact inverse information | 8,467,436 |

This qualifies the [actual interval and origin-index test](../phase_many/PLAN.doc.jsonl). It establishes neither an installed state nor a successful inverse of a weight change. The [frozen size rule](PLAN.doc.jsonl), [receipt](fourth.json) and [reproduction](REPLAY.doc.jsonl) include the failed compressor alternatives in both channels. The fourth tensor was used only for a reversible numerical encoding test.
