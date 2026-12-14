# How much can a single cell influence?

This is an additional analysis of the [completed native test](TABLES.md). It was suggested by the measured multiplicities. It changes no test threshold.

Fix all factors and all input coordinates except one. Suppose that coordinate has m eligible starting words giving exactly the same ordinary merged output. Consider an inverse required to work on **every** one of the m possibilities. If at most g particular output cells can depend on this choice, every upper 15 bits must match the ordinary merge and nothing else can vary, the m possible messages fit in at most 2^g strings. Hence g is at least ceil(log₂ m). The set of g cells is fixed as the source varies. Counting just the cells changed on an individual run does not give this bound.

Preserving the row histogram makes the argument stronger. Now even the number k of odd low bits in those cells is constant. There are at most binom(g,k) choices and therefore at most binom(g,floor(g/2)). Bins with different upper bits can reduce this further. This is a necessary condition. It need not be attainable.

The [row certificates](measured/17-solo-S4-svd_lora.jsonl.gz) include a multiplicity of **257** in zero-based row 78 of the layer 17 projection after the SVD-initialized amendments fit. At least nine output cells must be able to depend on this one starting entry, or at least eleven if the histogram is fixed. Eight bits admit 256 strings. Ten cells of equal low-bit count admit at most 252.

[Recomputing the maxima](locality.py) identifies [16 of 26 matrices](locality.json) containing a multiplicity above four. An independent two-coordinate update cannot guarantee this kind of recovery on those full classes. The disjoint pair **encoders** in the experiment also read the entire row before selecting pairs, and therefore escape the independence assumption. A side index, a wider bit allowance, knowledge of other checkpoint constraints, or the ability to retrieve the start changes the argument. Nothing here rules out locally invertible arithmetic on a different alphabet.
