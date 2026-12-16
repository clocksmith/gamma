# Correction before the first generation

The worker matched the unadapted control against an impossible 61-character SHA-256 string. Restore the missing 623 in the constant using the [frozen base probe digest](recount.py). Verified both other full controls against their committed active events. No change to calibration, inputs, arms, eligibility, scoring, or the bitwise equality requirement.

The first setup attempt lacked two checksum lists and stopped before launch. After those files were supplied, calibration completed in 74.25 s, base recovery succeeded and the first full prompt check stopped the worker before generation. Retained the failed directories privately.

| Attempt | SHA-256 of events | SHA-256 of stderr |
|---|---|---|
| Setup | 08ccaa5fbbaf4abc85ef85cae9dc03e3f5aaf0b321679c0e9108d2330c0885db | 18c6140be654424d4ceb6bb5dd4bf216c35925030683e5d21ff1bc8a96bd9f1b |
| Control | 4a760293591909e2c49134fe0ce43c8a8d6c93b614910f1181d994ea09ef86ca | a1e57148ae73502472bb7bd3588a5056b155a3e356a121d2ac832ca8b097ae86 |

Both exited 1. The calibration packet was `185983deed5ef2078bf40d67b8f093a9035a500902f59240dec5d96d5e0d0847`.

Apply `patch -s -o transfer_corrected.py transfer_bank.py < transfer_digest.diff` to the frozen worker in scratch and require SHA-256 `f33a0db7282af879560609147a8acb1c088afe73b6e035d0654f741d22ff2771`. Substitute that file for transfer_bank.py in the [original procedure](TRANSFER.md). Use a clean output directory and repeat calibration.
