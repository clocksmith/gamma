# Minimum over unrestricted scalar parity codes

When we allow both scalars to change, the best linear twelve-to-eight-bit map requires **708/256 = 2.765625** changes per byte for uniform messages. This beats the phase method's 2.833 per byte. Thus the limit on changing both words in a pair matters even before encoding actual tensors.

All 490,314 generator multisets were covered twice. The minimum occurs at columns (1, 3, 5, 6, 9, 10, 12, 14) in the frozen ordering. Use rows (23, 170, 204, 240) and [this decoder](RELAX.md) in the experiment. The compressed counts in [relax.txt](relax.txt) enumerate scores over parameterizations, including codes in the same equivalence class. A second calculation evaluated 207,059 distinct sorted row tuples. See [check_relax.py](check_relax.py).
