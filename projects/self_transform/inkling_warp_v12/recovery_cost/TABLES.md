# How much of the counted ambiguity must be carried?

The minimum field depends on all three delivered matrices and the 32,514-word BF16 source alphabet. It has no header. Independent packing uses one field per coordinate. The ratio excludes the three 8-byte lengths and per-site byte padding. The last column includes both. Each alternative has the same 42,467,328-byte live weight allocation.

## BF16 active

| Active set | Minimum bits | Packed bits | Ratio | Minimum whole bytes | Framed bytes |
|:--|--:|--:|--:|--:|--:|
| C | 796,517 | 800,103 | 1.00450 | 99,565 | 100,038 |
| D | 538,939 | 541,258 | 1.00430 | 67,368 | 67,682 |
| H | 996,159 | 1,000,880 | 1.00474 | 124,520 | 125,135 |
| V | 915,168 | 919,400 | 1.00462 | 114,396 | 114,950 |
| CD | 991,935 | 996,633 | 1.00474 | 123,992 | 124,604 |
| CV | 1,193,164 | 1,199,076 | 1.00496 | 149,146 | 149,911 |
| HC | 1,240,417 | 1,246,588 | 1.00497 | 155,053 | 155,849 |
| HD | 1,102,528 | 1,107,822 | 1.00480 | 137,816 | 138,503 |
| HV | 1,291,907 | 1,298,421 | 1.00504 | 161,489 | 162,328 |
| VD | 1,142,297 | 1,147,888 | 1.00490 | 142,788 | 143,511 |
| CVD | 1,378,414 | 1,385,326 | 1.00501 | 172,302 | 173,191 |
| HCD | 1,332,815 | 1,339,487 | 1.00501 | 166,602 | 167,462 |
| HCV | 1,484,100 | 1,491,706 | 1.00513 | 185,513 | 186,488 |
| HVD | 1,428,297 | 1,435,690 | 1.00518 | 178,538 | 179,487 |
| HCVD | 1,609,731 | 1,618,250 | 1.00529 | 201,217 | 202,307 |

## FP16 active

| Active set | Minimum bits | Packed bits | Ratio | Minimum whole bytes | Framed bytes |
|:--|--:|--:|--:|--:|--:|
| C | 36,268 | 36,688 | 1.01158 | 4,534 | 4,611 |
| D | 26,924 | 27,214 | 1.01077 | 3,366 | 3,427 |
| H | 45,724 | 46,237 | 1.01122 | 5,716 | 5,805 |
| V | 42,097 | 42,588 | 1.01166 | 5,263 | 5,349 |
| CD | 45,825 | 46,349 | 1.01144 | 5,729 | 5,819 |
| CV | 56,284 | 56,910 | 1.01112 | 7,036 | 7,139 |
| HC | 58,719 | 59,399 | 1.01158 | 7,340 | 7,450 |
| HD | 51,542 | 52,139 | 1.01158 | 6,443 | 6,543 |
| HV | 61,984 | 62,672 | 1.01110 | 7,748 | 7,859 |
| VD | 54,266 | 54,876 | 1.01124 | 6,784 | 6,885 |
| CVD | 67,165 | 67,912 | 1.01112 | 8,396 | 8,515 |
| HCD | 64,053 | 64,765 | 1.01112 | 8,007 | 8,121 |
| HCV | 72,980 | 73,763 | 1.01073 | 9,123 | 9,246 |
| HVD | 70,022 | 70,775 | 1.01075 | 8,753 | 8,873 |
| HCVD | 80,837 | 81,791 | 1.01180 | 10,105 | 10,250 |

The storage minimum applies to a fixed field, given the output and shifts, over all compatible source tensors. It does not incorporate any distribution, registry, model file or weight sharing. A caller allowed to change the delivered numbers can use a different code.
