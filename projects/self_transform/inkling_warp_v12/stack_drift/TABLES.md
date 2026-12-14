# Error carried between changes

The same 21,233,664 weights see 100 changes. A state counts only if every word at all three sites agrees. The last column counts what would still be wrong if the final buffer were exported to BF16. The two idle variants actually perform that export and re-expand on each of the ten returns.

| Rule | Correct states | First mismatch | Exact removals / 6 | Correct returns / 10 | Final wrong words | Wrong after BF16 export |
|:--|--:|--:|--:|--:|--:|--:|
| bf16-difference | 1 | 2 | 0 | 0 | 15,646,651 | 15,646,651 |
| bf16-replace | 1 | 2 | 0 | 0 | 15,646,729 | 15,646,729 |
| bf16-snap | 1 | 2 | 0 | 0 | 1,773,518 | 1,773,518 |
| fp16-difference | 1 | 2 | 0 | 0 | 146,637 | 146,637 |
| fp16-replace | 1 | 2 | 0 | 0 | 146,649 | 146,649 |
| fp16-snap | 1 | 2 | 0 | 0 | 46,864 | 46,864 |
| fp32-difference | 1 | 2 | 0 | 0 | 13,293,012 | 27 |
| fp32-replace | 1 | 2 | 0 | 0 | 1,408,995 | 5 |
| fp32-snap | 2 | 3 | 0 | 0 | 5 | 5 |
| fp32-difference-idle | 1 | 2 | 0 | 0 | 15 | 15 |
| fp32-replace-idle | 1 | 2 | 0 | 0 | 5 | 5 |
| fp32-repair | 100 | none | 6 | 10 | 0 | 0 |

All 12 methods match the first installation of H. Every ordinary rule misses all six removals HCV → CV. FP32 repair is compared with its own direct image, which intentionally differs from ordinary addition at some coordinates. There is no comparison of task performance here.

## Difference from direct installation

| Rule | Live bytes | Largest mismatch count | Peak absolute error | Peak error on return |
|:--|--:|--:|--:|--:|
| bf16-difference | 42,467,328 | 17,404,170 | 0.00976562 | 0.00976562 |
| bf16-replace | 42,467,328 | 17,404,153 | 0.00976562 | 0.00976562 |
| bf16-snap | 42,467,328 | 1,773,518 | 0.00244141 | 0.00219727 |
| fp16-difference | 42,467,328 | 11,716,197 | 0.000976562 | 0.000488281 |
| fp16-replace | 42,467,328 | 11,716,093 | 0.000976562 | 0.000488281 |
| fp16-snap | 42,467,328 | 46,864 | 2.57492e-05 | 2.57492e-05 |
| fp32-difference | 84,934,656 | 14,984,405 | 3.57628e-07 | 3.57628e-07 |
| fp32-replace | 84,934,656 | 1,408,995 | 2.23517e-07 | 2.16067e-07 |
| fp32-snap | 84,934,656 | 5 | 1.16415e-10 | 1.16415e-10 |
| fp32-difference-idle | 84,934,656 | 8,941,834 | 1.19209e-07 | 9.31323e-10 |
| fp32-replace-idle | 84,934,656 | 966,613 | 2.98023e-08 | 1.16415e-10 |
| fp32-repair | 84,934,656 | 0 | 0 | 0 |

## Original word mismatches at returns

| Rule | 10 | 20 | 30 | 40 | 50 | 60 | 70 | 80 | 90 | 100 |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| bf16-difference | 7,975,921 | 12,574,897 | 13,943,926 | 13,801,610 | 15,453,986 | 16,143,978 | 16,837,362 | 17,195,016 | 16,499,553 | 15,646,651 |
| bf16-replace | 7,975,993 | 12,574,888 | 13,943,939 | 13,801,643 | 15,453,987 | 16,143,962 | 16,837,367 | 17,195,039 | 16,499,606 | 15,646,729 |
| bf16-snap | 1,429,870 | 1,615,207 | 1,670,300 | 1,706,998 | 1,734,591 | 1,747,543 | 1,757,196 | 1,763,158 | 1,770,877 | 1,773,518 |
| fp16-difference | 80,236 | 100,377 | 114,129 | 129,457 | 143,952 | 147,727 | 149,939 | 150,837 | 150,161 | 146,637 |
| fp16-replace | 80,242 | 100,382 | 114,132 | 129,459 | 143,966 | 147,736 | 149,949 | 150,847 | 150,168 | 146,649 |
| fp16-snap | 39,854 | 43,460 | 44,459 | 45,298 | 45,896 | 46,186 | 46,492 | 46,518 | 46,735 | 46,864 |
| fp32-difference | 6,225,386 | 10,348,531 | 11,572,604 | 11,195,953 | 12,707,303 | 13,389,809 | 14,283,386 | 14,600,141 | 14,187,892 | 13,293,012 |
| fp32-replace | 1,049,322 | 1,246,687 | 1,297,682 | 1,347,264 | 1,363,301 | 1,369,185 | 1,392,856 | 1,391,785 | 1,399,853 | 1,408,995 |
| fp32-snap | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| fp32-difference-idle | 10 | 11 | 13 | 13 | 17 | 17 | 14 | 15 | 14 | 15 |
| fp32-replace-idle | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 | 5 |
| fp32-repair | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

The comparison counts signed zeros as different words even when they contribute zero numerical error. All counts refer to correlated exposures to the same weights.
