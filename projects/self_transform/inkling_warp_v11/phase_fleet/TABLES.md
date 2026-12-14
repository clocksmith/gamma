# Four whole numerical adapters in 144 projections

A, B, C and D are releases 1, 2, 6 and 9 in the [pinned roster](../peft_check/pins.json). Each row below is a distinct destination. The joint decoder uses conditional quarter turns. Products use the best independent-contribution decoder by uniform label cost, selected separately by destination and cell shape. All three use the same header rule.

## How many ordinary binary16 weights moved?

Savings include the headers. A positive difference means fewer words changed by the joint decoder at the same maximum one-step displacement. The final column requires at least 1,000,000 fewer changes than **each** alternative on the actual message.

| Active | Joint | Product | Parity | Saved vs product | Saved vs parity | Million |
|---|---|---|---|---|---|---|
| A | 225,882,538 | 226,422,293 | 288,347,289 | +539,755 | +62,464,751 | False |
| B | 244,300,288 | 246,468,770 | 288,562,112 | +2,168,482 | +44,261,824 | True |
| AB | 244,362,449 | 246,546,554 | 288,648,916 | +2,184,105 | +44,286,467 | True |
| C | 254,776,033 | 257,520,152 | 288,354,414 | +2,744,119 | +33,578,381 | True |
| AC | 254,748,343 | 257,578,972 | 288,481,621 | +2,830,629 | +33,733,278 | True |
| BC | 254,516,111 | 257,492,432 | 288,611,468 | +2,976,321 | +34,095,357 | True |
| ABC | 254,593,373 | 257,571,915 | 288,711,334 | +2,978,542 | +34,117,961 | True |
| D | 245,654,311 | 247,959,026 | 288,733,806 | +2,304,715 | +43,079,495 | True |
| AD | 245,722,559 | 248,008,309 | 288,807,798 | +2,285,750 | +43,085,239 | True |
| BD | 245,799,777 | 248,102,936 | 288,874,927 | +2,303,159 | +43,075,150 | True |
| ABD | 245,842,096 | 248,159,125 | 288,955,339 | +2,317,029 | +43,113,243 | True |
| CD | 255,892,992 | 258,981,692 | 288,786,592 | +3,088,700 | +32,893,600 | True |
| ACD | 255,957,236 | 259,043,299 | 288,837,315 | +3,086,063 | +32,880,079 | True |
| BCD | 256,025,718 | 259,119,161 | 288,919,303 | +3,093,443 | +32,893,585 | True |
| ABCD | 256,082,353 | 259,163,143 | 288,987,357 | +3,080,790 | +32,905,004 | True |

## Fidelity after the ordinary merge

The first three columns are sums of squared differences from the conventional binary16 merge. The last four numbers are sums of squared errors to the unrounded target. A pass requires both errors to be no larger than **either** alternative. These comparisons use full precision.

| Active | Joint | Product | Parity | Ordinary SSE | Joint SSE | Product SSE | Parity SSE | Both |
|---|---|---|---|---|---|---|---|---|
| A | 0.0265507089 | 0.0265814345 | 0.0344317432 | 0.00198228761 | 0.0283602205 | 0.028346837 | 0.0356654922 | False |
| B | 0.0289227736 | 0.0290776104 | 0.0350861316 | 0.00764847067 | 0.0359780706 | 0.0360073976 | 0.0402476203 | True |
| AB | 0.0289438459 | 0.029097744 | 0.0351093674 | 0.00764946743 | 0.0360012089 | 0.0360309557 | 0.0402713503 | True |
| C | 0.0311589718 | 0.0312950431 | 0.0364358636 | 0.0107632596 | 0.0408683928 | 0.040865252 | 0.0436267026 | False |
| AC | 0.0310531548 | 0.0312128481 | 0.0363170511 | 0.0107715849 | 0.0407703666 | 0.040785923 | 0.0434867286 | True |
| BC | 0.0304905361 | 0.0306827097 | 0.0356859071 | 0.0107998528 | 0.0403835244 | 0.0404158485 | 0.0429834549 | True |
| ABC | 0.0305123087 | 0.0307018271 | 0.0357130842 | 0.0108006299 | 0.040403935 | 0.0404320721 | 0.0430085798 | True |
| D | 0.0290890247 | 0.0292534076 | 0.0351481491 | 0.00804482274 | 0.0365212325 | 0.0365548646 | 0.0405943562 | True |
| AD | 0.0291158732 | 0.0292804471 | 0.0351916182 | 0.00804598934 | 0.0365503176 | 0.0365804023 | 0.0406405215 | True |
| BD | 0.0291301406 | 0.0292907829 | 0.0352017176 | 0.0080497217 | 0.0365684629 | 0.0365999534 | 0.0406549257 | True |
| ABD | 0.0291610374 | 0.0293252325 | 0.0352416325 | 0.00805065196 | 0.0366003299 | 0.036632485 | 0.0406938848 | True |
| CD | 0.0306648741 | 0.0308665466 | 0.035761762 | 0.0111981427 | 0.0409316566 | 0.0409664045 | 0.0433416796 | True |
| ACD | 0.0306905365 | 0.0308940209 | 0.0357935574 | 0.0111985153 | 0.0409598455 | 0.0409957375 | 0.0433754459 | True |
| BCD | 0.0306998963 | 0.0309024711 | 0.0358006986 | 0.011200701 | 0.0409716414 | 0.0410070898 | 0.0433841302 | True |
| ABCD | 0.0307268119 | 0.0309284868 | 0.0358332781 | 0.0112007636 | 0.0409980594 | 0.0410350365 | 0.0434158009 | True |

## Where the bits went

Each deployed state carries 71,500,900 common library bytes, 4,080 headers of 133 bytes, and the strip-local recovery information below, inside the edited buffer. Recovery bytes include rounding to whole bytes in each strip. Header counts are moved weights. Body counts include all remaining changes. At base the library is external.

| Active | Recovery bytes | Joint header | Product header | Parity header | Joint body | Product body | Parity body |
|---|---|---|---|---|---|---|---|
| A | 47,727 | 2,151,795 | 2,151,920 | 2,155,199 | 223,730,743 | 224,270,373 | 286,192,090 |
| B | 106,625 | 2,122,714 | 2,122,831 | 2,123,408 | 242,177,574 | 244,345,939 | 286,438,704 |
| AB | 131,125 | 2,122,423 | 2,121,357 | 2,121,835 | 242,240,026 | 244,425,197 | 286,527,081 |
| C | 62,283 | 2,105,863 | 2,107,229 | 2,107,072 | 252,670,170 | 255,412,923 | 286,247,342 |
| AC | 94,611 | 2,106,294 | 2,106,449 | 2,105,912 | 252,642,049 | 255,472,523 | 286,375,709 |
| BC | 127,386 | 2,105,860 | 2,105,269 | 2,106,818 | 252,410,251 | 255,387,163 | 286,504,650 |
| ABC | 151,066 | 2,106,304 | 2,105,203 | 2,105,440 | 252,487,069 | 255,466,712 | 286,605,894 |
| D | 149,635 | 2,118,117 | 2,118,438 | 2,120,076 | 243,536,194 | 245,840,588 | 286,613,730 |
| AD | 170,794 | 2,118,140 | 2,118,260 | 2,119,403 | 243,604,419 | 245,890,049 | 286,688,395 |
| BD | 189,496 | 2,119,945 | 2,120,596 | 2,120,633 | 243,679,832 | 245,982,340 | 286,754,294 |
| ABD | 207,599 | 2,119,404 | 2,120,099 | 2,120,103 | 243,722,692 | 246,039,026 | 286,835,236 |
| CD | 169,576 | 2,105,457 | 2,105,848 | 2,105,663 | 253,787,535 | 256,875,844 | 286,680,929 |
| ACD | 190,174 | 2,106,464 | 2,105,304 | 2,106,324 | 253,850,772 | 256,937,995 | 286,730,991 |
| BCD | 208,499 | 2,105,062 | 2,104,318 | 2,105,052 | 253,920,656 | 257,014,843 | 286,814,251 |
| ABCD | 226,365 | 2,106,803 | 2,105,272 | 2,105,523 | 253,975,550 | 257,057,871 | 286,881,834 |

## Timing and memory

The separate initial transfers and setup took 1204.68 s for the base and 84.32 s for the four releases. Wall time including these stages was 8622.12 s. These CPU measurements cover one sequential run per arm. The first five timing columns are sums over 20 steps in seconds. The next three columns summarize total transition time in seconds.

| Decoder | Read | Unpack | Layout | Preflight | Commit | Median | p90 | Max |
|---|---|---|---|---|---|---|---|---|
| joint | 98.897 | 245.064 | 489.032 | 921.101 | 662.690 | 133.111 | 143.769 | 147.600 |
| product | 99.100 | 245.992 | 488.876 | 924.154 | 665.937 | 133.051 | 144.385 | 146.980 |
| parity | 98.572 | 245.291 | 492.808 | 956.697 | 697.547 | 137.143 | 146.994 | 151.798 |

Byte counts are peaks. Combined RSS sums the two high-water marks conservatively on each step. Rank buffer means origin indices and hashes obtained by decoding. Choice tables are encoder scratch. All runs load the full 1,376 bytes for all decoder options.

| Decoder | Parent | Reader | Combined | Rank buffer | Choice tables |
|---|---|---|---|---|---|
| joint | 2,232,647,680 | 113,852,416 | 2,346,467,328 | 373,245 | 18,506 |
| product | 2,232,647,680 | 114,114,560 | 2,346,762,240 | 373,245 | 18,566 |
| parity | 2,232,647,680 | 113,934,336 | 2,346,582,016 | 373,245 | 10,031 |

Each entry includes reading the incoming state, decoding, layout calculation, preflight, writing, comparisons and hashing. The final three columns list seconds.

| Step | From | To | Joint | Product | Parity |
|---|---|---|---|---|---|
| 1 | Base | A | 69.737 | 68.618 | 73.537 |
| 2 | A | AB | 121.015 | 120.461 | 126.023 |
| 3 | AB | ABC | 132.812 | 133.208 | 136.843 |
| 4 | ABC | ABCD | 144.975 | 144.385 | 148.163 |
| 5 | ABCD | BCD | 147.600 | 146.980 | 151.798 |
| 6 | BCD | CD | 143.769 | 142.982 | 146.994 |
| 7 | CD | D | 133.854 | 132.894 | 136.551 |
| 8 | D | Base | 53.057 | 53.278 | 54.296 |
| 9 | Base | D | 71.840 | 73.269 | 75.353 |
| 10 | D | CD | 131.496 | 132.195 | 135.478 |
| 11 | CD | BCD | 142.704 | 145.094 | 146.290 |
| 12 | BCD | BD | 137.911 | 138.982 | 142.193 |
| 13 | BD | ABD | 131.586 | 132.131 | 135.471 |
| 14 | ABD | AD | 129.048 | 129.784 | 133.641 |
| 15 | AD | ACD | 133.411 | 133.963 | 137.589 |
| 16 | ACD | AC | 138.295 | 139.974 | 142.343 |
| 17 | AC | C | 133.562 | 135.009 | 137.443 |
| 18 | C | BC | 136.103 | 136.508 | 139.447 |
| 19 | BC | B | 131.305 | 131.493 | 137.785 |
| 20 | B | Base | 52.703 | 52.851 | 53.676 |

## Predeclared checks

| Check | Result |
|---|---|
| Every intermediate state, each exit and each complete path | True |
| Prior comparison over sixteen label shifts | False |
| Million fewer movements in every state | False |
| Both squared errors in every state | False |

All statements concern numerical installation. Exact undo returns the initial binary16 words. Agreement on the cast to BF16 is a check against the ordinary binary16 merge. No task answers were scored by this test.
