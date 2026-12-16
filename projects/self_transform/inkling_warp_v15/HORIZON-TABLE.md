# How much could switching programs still save on one fixed expert layout?

| Pick on | Measure on | Fixed | Fixed s | Best choice s | Saved % |
|---|---|---|---:|---:|---:|
| Both | Both | timed | 127.816 | 126.000 | +1.420 |
| First | Second | timed | 128.289 | 126.987 | +1.014 |
| Second | First | timed | 127.343 | 127.239 | +0.082 |
| Length | Both | timed | 127.816 | 126.787 | +0.805 |

| Method | History B | Prepare s | Updates s | Named search s | Serve 16 s |
|---|---:|---:|---:|---:|---:|
| timed | 7,372,904 | 1.154 | 335.618 | 2676.814 | 127.816 |
| fresh | 7,372,904 | 1.122 | 319.210 | 3258.786 | 128.999 |
| shots | 91,916,064 | 15.840 | 0.000 | 0.000 | 129.767 |

| One-time cost | Best subset | Panels | Optimistic saving over best fixed % |
|---|---|---|---:|
| Warm | timed, fresh, shots | 1 | 1.420 |
| Prepare | timed, fresh, shots | limit | 1.420 |
| Plus updates | timed, fresh, shots | limit | 1.420 |
| Plus search | timed, fresh, shots | limit | 1.420 |

Other recorded GPU engine time 0.000 ms. The bound omits common setup and the cost of predicting a choice.
Stop a speed selector for this panel.
