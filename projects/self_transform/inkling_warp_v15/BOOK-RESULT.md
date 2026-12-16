# One 15,967-byte file can recover the edit and its application check

**One copy of the demonstrations is enough.** The reconstructed instruction file produced all 128 original input token sequences in each mode. Replaying the previous model answers through the recovered application reproduced all 3,072 correctness flags across 24 configurations. This is an encoding result on open requests. It does not raise either score.

| Configuration | Exact /128 | Gained | Lost | Prompt tokens | Prefill and decoding s |
|---|---:|---:|---:|---:|---:|
| Four examples and domain check | 74 | 0 | 0 | 31,453 | 1085.72 |
| Attention edit and fallback check | 70 | 11 | 15 | 16,926 | 357.03 |

The [original CPU batches](USUAL-TABLE.md) exclude program construction, loading, retrieval, application checks and rollback. Different answers broke in each mode. The faster edit misses four more on net. Neither a paired time trial nor matched quality is established. Both settings were selected after inspection.

The [underlying file](BOUND.md) stores the examples and a recoverable exact attention program in 15,934 bytes. Add one policy byte and a 32-byte integrity digest. The earlier [standalone phrase file](LOOKUP-RESULT.md) is unnecessary. The unedited policy does not need the attention coefficients and could instead omit those bytes. Expanded weights, the lookup table in working memory, tokenizer, generator and shared application code remain separate.

## Reproduction

The low twelve choices run retrieval and the high twelve run the attention correction. Within each half, select the dictionary by integer division by four and the action on an overlap by remainder in the order given in [the procedure](LOOKUP.md). The chosen bytes are 6 and 23. Check [all digests](receipts/repair-book.json). The program contains fitting examples and stays private.

Run python3 -B repair_book.py BUNDLE DESKS_JSON OPEN_DIRECTORY TOKENIZER USUAL01 in the pinned grading environment after reconstructing the original file. Two processes gave identical outputs in 2.45 and 2.48 seconds, peaking at 550,043,648 and 487,505,920 bytes. These include loading Python and all checks on the recorded calls. No new inference. Recount with python3 -B repair_replay.py after checking BOOK-RESULT.sha256.
