# Predicted order before any new mask grades

Predicted decrease in mean training token loss using the negative derivative along the saved correction at zero strength.

| Rank | Mask | Predicted decrease |
|---:|---|---:|
| 1 | core | 0.7974227 |
| 2 | vonly | 0.6712694 |
| 3 | middlekv | 0.4964024 |
| 4 | qonly | 0.3975696 |
| 5 | outer | 0.3367817 |
| 6 | konly | 0.0653654 |

Commitment `6f6f6673871613962f6e5490ca137ac6f1eeb135f0e83ee771f0413467b2c505`.

## Alternating rows and columns

| Scope | Basis | Edit energy % | Gradient % | Response upper % | Rounded edit % |
|---|---|---:|---:|---:|---:|
| whole | Immutable | 0.011874 | 0.039714 | 1.008840 | 0.011872 |
| whole | Target | 0.010777 | 0.042886 | 0.953716 | 0.010776 |
| whole | Random median | 0.004677 | 0.007836 | 0.957343 | 0.004676 |
| qonly | Immutable | 0.004842 | 0.017632 | 0.624892 | 0.004841 |
| qonly | Target | 0.005209 | 0.016720 | 0.671900 | 0.005209 |
| qonly | Random median | 0.002827 | 0.002734 | 0.662006 | 0.002827 |
| konly | Immutable | 0.015793 | 0.047500 | 2.177099 | 0.015792 |
| konly | Target | 0.019894 | 0.051106 | 2.364839 | 0.019892 |
| konly | Random median | 0.008670 | 0.008273 | 1.965249 | 0.008669 |
| vonly | Immutable | 0.033482 | 0.042346 | 2.234054 | 0.033479 |
| vonly | Target | 0.023484 | 0.046118 | 1.620402 | 0.023482 |
| vonly | Random median | 0.007940 | 0.008548 | 1.884032 | 0.007940 |

Filters passed False. Device wall 271.39 seconds, peak 32,745,372 KiB.
