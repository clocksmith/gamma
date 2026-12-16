# One bit per coordinate or one number per selected entry?

Percent squared error reduction. Prompt column uses the same second half of the intact-versus-bare contrast even when the directions came from a different contrast.

| Contrast | Code | Bytes | First 8 | Other 8 | Prompt | Q | K | V |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| prompt | mean | 983,040 | 94.102 | 90.114 | – | 89.650 | 90.615 | 90.560 |
| prompt | sign | 15,976 | 44.372 | 42.567 | 42.567 | 41.467 | 45.974 | 40.418 |
| prompt | spread | 15,976 | 46.037 | 44.179 | 44.179 | 42.002 | 48.590 | 43.298 |
| prompt | walsh | 15,976 | 0.654 | 0.647 | 0.647 | 0.404 | 0.893 | 0.908 |
| prompt | random | 15,976 | 0.076 | 0.071 | 0.071 | 0.031 | 0.074 | 0.167 |
| prompt | entries | 15,975 | 14.616 | 13.946 | 13.946 | 6.538 | 24.636 | 17.194 |
| prompt | hadamard | 15,975 | 13.177 | 12.571 | 12.571 | 8.320 | 20.292 | 12.140 |
| mismatch | mean | 983,040 | 95.566 | 93.878 | – | 93.913 | 94.080 | 93.554 |
| mismatch | sign | 15,976 | 39.852 | 39.449 | 24.163 | 38.981 | 42.347 | 37.198 |
| mismatch | spread | 15,976 | 40.981 | 40.628 | 25.443 | 39.440 | 43.920 | 39.706 |
| mismatch | walsh | 15,976 | 0.601 | 0.599 | 0.366 | 0.385 | 0.857 | 0.825 |
| mismatch | random | 15,976 | 0.072 | 0.069 | 0.041 | 0.049 | 0.102 | 0.081 |
| mismatch | entries | 15,975 | 13.726 | 13.498 | 7.156 | 8.904 | 18.778 | 18.726 |
| mismatch | hadamard | 15,975 | 12.937 | 12.684 | 6.187 | 10.360 | 16.399 | 14.097 |
| pairing | mean | 983,040 | 89.835 | 84.641 | – | 84.079 | 85.557 | 84.922 |
| pairing | sign | 15,976 | 45.755 | 43.500 | 2.467 | 43.190 | 45.349 | 41.970 |
| pairing | spread | 15,976 | 47.128 | 44.849 | 3.062 | 43.748 | 47.109 | 44.818 |
| pairing | walsh | 15,976 | 0.644 | 0.598 | 0.056 | 0.412 | 0.812 | 0.802 |
| pairing | random | 15,976 | 0.071 | 0.062 | 0.003 | 0.026 | 0.040 | 0.181 |
| pairing | entries | 15,975 | 17.447 | 16.620 | 0.327 | 10.658 | 23.379 | 23.315 |
| pairing | hadamard | 15,975 | 16.359 | 15.507 | -0.443 | 11.137 | 21.087 | 19.627 |

Pairing reduction 44.849%. Difference from best other compact code +1.349 points. Matching associations on the whole prompt contrast +18.736 points.
Stop the spread hypothesis.
