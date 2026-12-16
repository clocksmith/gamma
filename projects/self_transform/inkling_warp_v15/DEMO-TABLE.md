# Lossless four-example transport

| Item | Count |
|---|---:|
| Original framed UTF-8 bytes | 1,886 |
| Eight joined fields, bytes | 1,513 |
| Compressed bytes | 455 |
| With header and SHA-256, bytes | 495 |
| Packing candidates | 2,304 |
| Single-byte changes rejected | 495 |
| Extra input tokens per request | 430 |
| Prompt hashes equal to the physical device trace | 16/16 |

Packet SHA-256 27362f0e12e70399e67a0630429d6c497f1b637b36abf8b38dc2c9eec213cc7b. Header 444d313512070104. zlib 1.2.12.
