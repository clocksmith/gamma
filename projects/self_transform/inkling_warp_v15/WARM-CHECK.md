# Restored example and specialist histories

| Method | Prefix tokens | KV B | KV plus loop B | Metadata B | Preparation ms | Save ms | Facts kept |
|---|---:|---:|---:|---:|---:|---:|---:|
| timed | 18 | 3,538,944 | 7,372,800 | 104 | 1687.91 | 9.30 | 15/15 |
| fresh | 18 | 3,538,944 | 7,372,800 | 104 | 1384.68 | 6.69 | 15/15 |
| shots | 448 | 88,080,384 | 91,914,240 | 1824 | 18081.97 | 10.00 | 15/15 |

Model load 63.816 s. Peak tracked GPU buffers 13,514,575,184 B. Maximum sampled RSS 9,634,291,712 B. Base, active and restored fact logits match their respective full-input runs.

One restoration per program was exercised through generation. No timing inference.
