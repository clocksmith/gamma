# Three readouts in the existing weight buffer

All 147,456 selected Inkling BF16 words shared three fixed bits. We stored three fitted readout bodies in those positions. Each active readout could be decoded exactly. Removing the first while retaining the other two worked on all ten attempts, without reading the removed file or a saved copy of the base weights. After 100 changes the full 921,867,264-byte head was identical to the starting head.

[Prior conditions](PLAN.doc.jsonl) · [Timing and memory](TABLES.doc.jsonl) · [Independent check](judge_lanes.py) · [Reproduce](REPLAY.doc.jsonl)

## How this is possible

The observed positions 14, 13 and 12 all start at 011. Reject any other starting pattern. The bit in position 12 holds one sign choice for each weight in [BF01](../bithead/README.md). Position 13 holds the [FQ01](../route/README.md) code stream and position 14 the binary classifier. Each file contains 18,432 body bytes and a 64-byte envelope. The three files still cost 55,488 bytes on disk. Once installed, reading a program means extracting its bits. Deleting one means restoring only its fixed bit. The other 13 bits per original word never changed.

The three resident bodies need no additional storage beyond that head. Runtime state includes the mask, layout, row IDs and decoder. Verification uses expected state digests and file digests. The FQ01 alphabet is shared. A full readout expands into a 589,824-byte working view. Tagged rows must pass through the decoder. An ordinary BF16 multiply would misinterpret them.

## Which alternative wins?

| Method | Median switch | Maximum | Median removal of A from ABC | Median FQ01 decode |
|---|---:|---:|---:|---:|
| Interleaved bits | 0.283 ms | 0.346 ms | 0.254 ms | 0.130 ms |
| Simple byte packing | 0.286 ms | 0.373 ms | 0.254 ms | 0.158 ms |
| Separate packets | 0.011 ms | 0.034 ms | 0.00052 ms | 0.106 ms |

One CPU thread, warm filesystem, one ordered stream per method. Both physical methods checked source and destination hashes of the 294,912 affected bytes. They also reproduced all 180 decoded coefficient arrays each. Separate packets avoid all writes and weight hash checks and occupy 55,488 more bytes when all three are active. Expanding once and keeping all three matrices takes 1,769,472 bytes and makes selection a pointer change.

Ordinary packing matched capacity exactly. Separate packets switched faster. These are representations of three readouts for one task, selected externally. The study measured coefficient identity, memory and CPU switching. It did not run inference or establish useful composition of distinct skills. It cannot support a timing claim about layer 17 or 23.
