# One next token after the name and first argument

All scores are the final capped logits for comma minus colon. In particular a positive number favors comma over colon. The winner column uses **all 200,058 tokens**. A dash in the observed column means the original free generation did not share this prefix or the method was evaluated only on the forced context.

## After `fn paddle(a`

| Intervention | Comma | Colon | Difference | Winner | Lead over second | Observed |
|:--|--:|--:|--:|:--|--:|:--|
| base | 25.57275 | 28.74959 | -3.17683 | colon | 3.17683 | — |
| syntax | 28.57369 | 25.86226 | +2.71143 | comma | 2.71143 | — |
| shots | 26.37182 | 7.73871 | +18.63311 | comma | 18.60174 | comma |
| teacher | 26.44815 | 24.19761 | +2.25055 | comma | 2.25055 | comma |
| rank4 | 29.05803 | -6.62700 | +35.68503 | comma | 17.42379 | comma |
| q2 | 29.26705 | 11.05869 | +18.20836 | comma | 13.21367 | comma |
| fwht | 27.17554 | 28.62802 | -1.45248 | colon | 1.45248 | — |
| separate shift | 28.31377 | 28.24414 | +0.06964 | comma | 0.06964 | comma |
| real shears | 28.34373 | 28.20025 | +0.14347 | comma | 0.14347 | comma |
| cross-group | 28.16438 | 28.27333 | -0.10895 | colon | 0.10895 | colon |
| S | 28.09612 | 28.31878 | -0.22266 | colon | 0.22266 | colon |
| R | 28.24672 | 28.29547 | -0.04875 | colon | 0.04875 | colon |
| H | 28.18237 | 28.25701 | -0.07464 | colon | 0.07464 | colon |
| C | 28.28617 | 28.20986 | +0.07631 | comma | 0.07631 | comma |
| C virtual | 28.28617 | 28.20986 | +0.07631 | comma | 0.07631 | — |
| P | 28.28616 | 28.21020 | +0.07597 | comma | 0.07597 | — |
| U | 29.48762 | 25.14400 | +4.34362 | comma | 4.34362 | — |
| L0 | 28.33297 | 28.23369 | +0.09928 | comma | 0.09928 | — |

## All requests

S keeps only the fixed shift. R adds the turn and H adds the waves, each in isolation. C combines them. L0 adds logits under R and H and subtracts S. P makes that same addition on the weights before a forward pass. U rescales S to match the size of C in each layer. The two differences after U split C − L0 into the downstream effect and the effect of composing the two transformations. Prefix agreement checks the four original freely generated winners at this point.

| Request | S | R | H | C | L0 | P | U | P − L0 | C − P | Prefix agreement |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|:--|
| beacon | +0.22166 | +0.38309 | +0.32784 | +0.58994 | +0.48928 | +0.58980 | +4.80228 | +0.10053 | +0.00014 | yes |
| brook | -0.08980 | +0.14577 | +0.10805 | +0.22481 | +0.34362 | +0.22489 | +4.39064 | -0.11873 | -0.00008 | yes |
| chime | +0.38413 | +0.55630 | +0.37860 | +0.71806 | +0.55077 | +0.71797 | +5.68756 | +0.16721 | +0.00009 | yes |
| clockwise | -0.13139 | +0.23823 | +0.17311 | +0.25836 | +0.54273 | +0.25825 | +4.44366 | -0.28448 | +0.00011 | yes |
| feather | +0.06219 | +0.29495 | +0.22206 | +0.53045 | +0.45481 | +0.53044 | +4.64666 | +0.07563 | +0.00001 | yes |
| moss | -0.02707 | +0.22292 | +0.03274 | +0.32591 | +0.28274 | +0.32622 | +4.64582 | +0.04348 | -0.00031 | yes |
| paddle | -0.22266 | -0.04875 | -0.07464 | +0.07631 | +0.09928 | +0.07597 | +4.34362 | -0.02331 | +0.00035 | yes |
| pencil | +0.30399 | +0.45476 | +0.28468 | +0.49769 | +0.43545 | +0.53995 | +4.55295 | +0.10450 | -0.04225 | yes |

| Request | S | R | H | C | L0 | P | U | Inconsistent next tokens |
|:--|:--|:--|:--|:--|:--|:--|:--|:--|
| beacon | comma | comma | comma | comma | comma | comma | comma | — |
| brook | colon | comma | comma | comma | comma | comma | comma | — |
| chime | comma | comma | comma | comma | comma | comma | comma | — |
| clockwise | colon | comma | comma | comma | comma | comma | comma | — |
| feather | comma | comma | comma | comma | comma | comma | comma | — |
| moss | colon | comma | comma | comma | comma | comma | comma | — |
| paddle | colon | colon | colon | comma | comma | comma | comma | — |
| pencil | comma | comma | comma | comma | comma | comma | comma | — |

## Movement relative to C

| Site | S | R | H | P | U | U multiplier |
|:--|--:|--:|--:|--:|--:|--:|
| 11 | 0.38874657 | 0.79351776 | 0.53136095 | 0.99996297 | 1.00000065 | 2.57236994 |
| 17 | 0.40430088 | 0.78628374 | 0.54298681 | 1.00000113 | 0.99999836 | 2.47340548 |
| 23 | 0.39519171 | 0.79518757 | 0.54806349 | 0.99974829 | 1.00000275 | 2.53041745 |
