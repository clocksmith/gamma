# Timing within the split layout

| Method | Forward s | Reverse s | Tail inputs per order | Repeats | Full grade identical to CPU |
|---|---:|---:|---:|---:|---|
| timed | 127.343 | 128.289 | 660 | 16 | yes |
| fresh | 128.970 | 129.029 | 664 | 16 | yes |
| shots | 129.967 | 129.568 | 640 | 16 | yes |

Scheduled edit relative to each alternative. Resample the sixteen requests 20,000 times, keeping both orders together. Intervals are descriptive.

* Against shots +1.504% [-0.572, +3.378], faster on 11/16.

* Against fresh +0.918% [-0.525, +2.418], faster on 10/16.

Deliberate service pauses 68.405 s outside requests.
