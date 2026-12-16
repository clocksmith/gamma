# Can a certified bias still change the selection?

Per-position existence bounds for membership changes at visits two and three. Different positions may need incompatible programs. Shared prefixes count once per batch. Only the zero-example prompts determine eligibility.

| Demonstrations | Decisions | Proven reachable | Relaxed ceiling | Raw common shifts changing order |
|---|---:|---:|---:|---:|
| 0 | 25,152 | 13,291 (52.843%) | 15,338 (60.981%) | 0 |
| 1 | 29,904 | 18,565 (62.082%) | 21,260 (71.094%) | 0 |
| 2 | 35,328 | 22,743 (64.377%) | 25,886 (73.273%) | 0 |
| 4 | 56,568 | 38,005 (67.185%) | 43,108 (76.206%) | 0 |

All 48 slots. Margin bins in units of 1/2048. Boundary is eighth versus ninth. Order also checks adjacent selected experts. Left endpoints included.

| Context | Margin | <1 | 1–<5 | 5–<10 | 10–<20 | 20–<40 | ≥40 |
|---|---|---:|---:|---:|---:|---:|---:|
| facts | boundary | 565 | 2,126 | 1,968 | 2,873 | 3,375 | 4,309 |
| facts | order | 1,942 | 5,386 | 3,378 | 2,898 | 1,370 | 242 |
| 0 examples | boundary | 1,823 | 6,367 | 6,446 | 9,437 | 11,087 | 15,144 |
| 0 examples | order | 6,341 | 17,328 | 11,469 | 9,803 | 4,499 | 864 |
| 1 examples | boundary | 2,306 | 7,947 | 7,917 | 11,262 | 13,318 | 17,058 |
| 1 examples | order | 8,017 | 20,980 | 13,621 | 11,062 | 5,057 | 1,071 |
| 2 examples | boundary | 2,654 | 9,273 | 9,359 | 13,572 | 15,776 | 20,022 |
| 2 examples | order | 9,536 | 24,942 | 16,120 | 13,008 | 5,779 | 1,271 |
| 4 examples | boundary | 4,395 | 15,029 | 15,160 | 21,667 | 24,853 | 32,032 |
| 4 examples | order | 15,455 | 39,741 | 26,143 | 20,712 | 9,204 | 1,881 |

The combined witness changed 3,016 bias entries. All 15,216 ordered fact selections and all factual logit bits matched. Protected constraint construction and witness checks took 0.726 s, excluding capture. Total 361.6 s.
