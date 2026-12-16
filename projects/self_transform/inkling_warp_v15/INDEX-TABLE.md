# Public training-source intent screen

Each column scores 448 utterances. 2800 unique eligible requests in all 28 groups. Minimum per intent 100. NumPy, SciPy and scikit-learn 2.4.3 / 1.18.0 / 1.9.0.

| Examples each | Word features | Char features | Nearest | Mean | Ridge 0.1 | Ridge 1 | Best |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 4 | 830 | 2,595 | 350 | 364 | 371 | 369 | 82.81% |
| 8 | 1,398 | 3,908 | 367 | 391 | 403 | 400 | 89.96% |
| 64 | 5,557 | 10,953 | 412 | 420 | 435 | 435 | 97.10% |

Maximum remaining gain in the richest condition 2.90%. Ten points possible — False.

Largest unordered confusions for the best rich index, first method on ties.

* credit_limit and credit_limit_change — 3
* are_you_a_bot and what_can_i_ask_you — 1
* cancel and time — 1
* credit_limit and what_can_i_ask_you — 1
* fun_fact and what_can_i_ask_you — 1
