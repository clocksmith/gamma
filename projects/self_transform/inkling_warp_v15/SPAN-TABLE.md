# Two earlier states and the frozen third-pass classifier

The checker verified 276 distinct exclusions among 959 validation words. Each competitor mixture wins by more than 1/1024 logit throughout the real span of the two earlier states within radius 48. At most 683 of 959 third-pass decisions can be reproduced.

The evaluator reports 175 exclusions among 748 originally correct words. This caps retention at 573/748 and total accuracy at 784/959, even if every original error is corrected.

| Loss threshold | Reached |
| --- | --- |
| 8 losses rule out 99% retention | Yes |
| 38 losses exceed 5% | Yes |

| Input and classifier | Correct words of 959 | Exact documents of 64 |
| --- | --- | --- |
| First pass, frozen | 158 | 0 |
| Second pass, frozen | 310 | 0 |
| Third pass, frozen | 748 | 1 |
| Second pass, independently fitted | 624 | 0 |

The evaluator reports 327/959 matching second- and third-pass decisions with the frozen classifier. The public checker verifies the integer inequalities and receipt digests. It relies on the evaluator for the captured statistics, target classes and label comparisons, including the count of originally correct exclusions. Uncertified words remain unresolved. These bounds apply only to this validation set and frozen classifier.
