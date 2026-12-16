# Replacing a selected expert by its own earlier output

On the fixed trace with original answers, what could this avoid transferring?

| Rule | Fresh skips | Fresh GB | Saving | Timed skips | Timed GB | Saving | Examples skips | Examples GB | Saving |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| exact | 0/31968 | 155.028 | 0.00% | 0/31968 | 157.097 | 0.00% | 0/31104 | 503.984 | 0.00% |
| first6 | 7992/31968 | 131.629 | 15.09% | 7992/31968 | 133.478 | 15.04% | 7776/31104 | 478.624 | 5.03% |
| last | 30996/31968 | 84.327 | 45.61% | 31016/31968 | 85.141 | 45.80% | 31093/31104 | 421.107 | 16.44% |
| word | 2828/31968 | 141.252 | 8.89% | 2725/31968 | 143.345 | 8.75% | 3034/31104 | 488.679 | 3.04% |
| pair | 814/31968 | 151.171 | 2.49% | 853/31968 | 153.096 | 2.55% | 1000/31104 | 499.238 | 0.94% |
| same4 | 2354/31968 | 143.591 | 7.38% | 2424/31968 | 145.055 | 7.67% | 2682/31104 | 490.582 | 2.66% |
| word16 | 6187/31968 | 142.311 | 8.20% | 5912/31968 | 144.259 | 8.17% | 5301/31104 | 491.525 | 2.47% |
| pair16 | 2123/31968 | 151.096 | 2.54% | 2171/31968 | 152.989 | 2.62% | 1806/31104 | 500.577 | 0.68% |
| same416 | 5541/31968 | 143.573 | 7.39% | 5498/31968 | 145.148 | 7.61% | 4793/31104 | 492.794 | 2.22% |
| unbounded | 13155/31968 | 125.674 | 18.93% | 12730/31968 | 127.486 | 18.85% | 27478/31104 | 434.938 | 13.70% |

No bounded repeated-token rule saved ten percent in both compact arms.

GB are simulated host submissions including address transfers. Skips count only expert evaluations after the first token prediction.
