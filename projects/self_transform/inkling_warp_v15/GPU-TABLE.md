# AMD WebGPU | fixed continuation, three stages

One prefill of 13 tokens and 31 single steps. Each sample is the sum across three distinct runs covering 6, 36 and 6 block visits. The primary comparison is the GPU time for all blocks. The staged walls repeat surrounding work. Neither is resident end-to-end latency.

Quiet controls 6 / 6. Quiet matched blocks 12 / 12.

| Clock | Base ms | Zero ms | Active ms | Floor % | Zero/base Δ % | Median interval % | Active/zero Δ % |
|---|---:|---:|---:|---:|---:|---:|---:|
| gpu | 3756.098 | 3676.832 | 3456.860 | 19.084 | -4.282 | -13.378 to 4.323 | -6.837 |
| prefill | 492.175 | 523.370 | 466.813 | 11.264 | 7.567 | -8.202 to 13.058 | -11.698 |
| decode | 3261.301 | 3156.115 | 2962.227 | 21.221 | -5.517 | -16.200 to 3.383 | -6.649 |
| wall | 7869.814 | 7617.414 | 7481.450 | 20.652 | -1.580 | -13.762 to 4.086 | -1.704 |

Frozen decision — unresolved at this noise floor.

The active arm agreed with 31 to 31 of 32 original next-token choices along the forced prefix. This is a behavior check, not task accuracy.
