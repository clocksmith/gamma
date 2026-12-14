# Oracle fits of the three output projections

Entries are percentages of squared target change explained, relative to leaving the matrix unchanged. The first quantities use nearest-grid targets. The conservative ceiling and the factor fits use the floating target. The last digit of each printed value is rounded. The reference sum of squares and the exact losses multiplied by 60 are in the JSON summary.

| Target | Layer | Layout | Addressable | Free shifts | With turns and waves | Extra points | Improved bands /192 | Float ceiling | Two-bit factor fit | Rank one | Rank four |
|:--|--:|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| teacher | 11 | sibling | 66.5113 | 12.2382 | 12.2382 | 0.0000000 | 0 | 12.4073 | 54.0766 | 69.1365 | 82.9999 |
| teacher | 11 | cross | 66.5105 | 12.2379 | 12.2379 | 0.0000000 | 0 | 12.4070 | 54.0766 | 69.1365 | 82.9999 |
| teacher | 11 | split | 66.5117 | 12.2374 | 12.2374 | 0.0000000 | 0 | 12.4065 | 54.0766 | 69.1365 | 82.9999 |
| teacher | 11 | adjacent | 66.5128 | 12.2647 | 12.2647 | 0.0000000 | 0 | 12.4338 | 54.0766 | 69.1365 | 82.9999 |
| teacher | 17 | sibling | 67.0997 | 13.6052 | 13.6052 | 0.0000000 | 0 | 13.7707 | 47.8321 | 60.7133 | 81.7469 |
| teacher | 17 | cross | 67.1005 | 13.6040 | 13.6040 | 0.0000000 | 0 | 13.7694 | 47.8321 | 60.7133 | 81.7469 |
| teacher | 17 | split | 67.1007 | 13.6039 | 13.6039 | 0.0000000 | 0 | 13.7693 | 47.8321 | 60.7133 | 81.7469 |
| teacher | 17 | adjacent | 67.1030 | 13.4567 | 13.4567 | 0.0000000 | 0 | 13.6224 | 47.8321 | 60.7133 | 81.7469 |
| teacher | 23 | sibling | 66.1929 | 12.5119 | 12.5119 | 0.0000000 | 0 | 12.6668 | 64.8741 | 81.8653 | 91.7471 |
| teacher | 23 | cross | 66.1925 | 12.5105 | 12.5105 | 0.0000000 | 0 | 12.6654 | 64.8741 | 81.8653 | 91.7471 |
| teacher | 23 | split | 66.1951 | 12.5130 | 12.5130 | 0.0000000 | 0 | 12.6680 | 64.8741 | 81.8653 | 91.7471 |
| teacher | 23 | adjacent | 66.1947 | 11.9792 | 11.9794 | 0.0001509 | 2 | 12.1350 | 64.8741 | 81.8653 | 91.7471 |
| rank4 | 11 | sibling | 66.5167 | 12.9005 | 12.9005 | 0.0000000 | 0 | 13.0020 | 61.3668 | 74.0467 | 100.0000 |
| rank4 | 11 | cross | 66.5180 | 12.9004 | 12.9005 | 0.0001057 | 1 | 13.0020 | 61.3668 | 74.0467 | 100.0000 |
| rank4 | 11 | split | 66.5188 | 12.9015 | 12.9015 | 0.0000000 | 0 | 13.0031 | 61.3668 | 74.0467 | 100.0000 |
| rank4 | 11 | adjacent | 66.5171 | 12.6691 | 12.6691 | 0.0000000 | 0 | 12.7708 | 61.3668 | 74.0467 | 100.0000 |
| rank4 | 17 | sibling | 66.8300 | 10.9943 | 10.9950 | 0.0007379 | 9 | 11.0623 | 64.2846 | 73.7693 | 100.0000 |
| rank4 | 17 | cross | 66.8327 | 10.9939 | 10.9946 | 0.0006917 | 9 | 11.0619 | 64.2846 | 73.7693 | 100.0000 |
| rank4 | 17 | split | 66.8329 | 10.9942 | 10.9950 | 0.0007923 | 12 | 11.0622 | 64.2846 | 73.7693 | 100.0000 |
| rank4 | 17 | adjacent | 66.8317 | 10.7215 | 10.7219 | 0.0004257 | 5 | 10.7893 | 64.2846 | 73.7693 | 100.0000 |
| rank4 | 23 | sibling | 65.7202 | 12.9811 | 12.9838 | 0.0027045 | 17 | 13.0468 | 74.7050 | 87.2270 | 100.0000 |
| rank4 | 23 | cross | 65.7203 | 12.9798 | 12.9813 | 0.0014585 | 14 | 13.0443 | 74.7050 | 87.2270 | 100.0000 |
| rank4 | 23 | split | 65.7181 | 12.9822 | 12.9868 | 0.0045349 | 22 | 13.0498 | 74.7050 | 87.2270 | 100.0000 |
| rank4 | 23 | adjacent | 65.7182 | 12.1002 | 12.1041 | 0.0039028 | 25 | 12.1675 | 74.7050 | 87.2270 | 100.0000 |

Each row gives the paired family independent real translations in both coordinates for every row and band. The two-bit factor fit quantizes one singular component independently by side. It is a feasible numerical reference, not an optimum over compressed adapters. The unquantized rank comparisons use ordinary thin singular value decompositions. None of these rows contains a measured generation decision.
