# Six weight pairs, one byte and fewer changes than any linear parity map

Under the [same one-step limit](../native_library/CAPACITY.doc.jsonl), a 256-label code using conditional phases needs **2.83314 changes** per byte averaged over uniform starting symbols and messages. Its **worst starting word** needs 2.86719 changes averaged over messages. The minimum for a linear map reading both low bits from every pair is **2.97266**. Thus the six-pair result survives even without common randomness. It concerns a fixed payload, the information a decoder observes and an integer movement constraint. No result on response quality follows from this calculation.

We compared every eligible binary kernel on six pairs after quotienting out symmetries. There are 3,838,380 plane multisets and 437 orbits. Thirty permit all messages at every start. A second program independently enumerated the action of the 20,160 basis changes, checked all excluded orbits and rescored the 21,870 orientation cases of the remaining representatives. The selected binary control is stronger than two independent applications of the best three-pair code.

On three pairs the result covers **arbitrary** decoders of either observation, with shared random translation. The averages are 233/144 and 13/8 at four payload bits. Deterministic worst-start costs can reverse that smaller comparison. On six pairs we have **not** ruled out arbitrary nonlinear decoding of all twelve parities. A counting lower bound of 2.75 leaves room for improvement. The phase observation itself is a nonlinear function of the cell indices, equally implementable as a lookup. We are not attributing an effect to using complex arithmetic at runtime.

[Prior question](PLAN.doc.jsonl) · [Derivation](PROOF.doc.jsonl) · [Measured counts](TABLES.doc.jsonl) · [Orbit certificate](orbits.tsv) · [Independent check](check_classes.py)

## Reproduction

From a full checkout, run **bash verify.sh**. It uses Python, NumPy and shasum. Set **REBUILD=1** to regenerate the C++17 orbit list as well. Every line gives six plane indices, orbit size and a status. A status of −2 means the proposed four-dimensional kernel has smaller dimension, −1 means coverage holds, and a nonnegative value gives six two-bit forbidden letters witnessing failure. Coverage rows add the optimum sum and first minimizing orientation. Sorting order and bit assignment are defined in classes.cpp.

The first run of the independent checker stopped on a NumPy shape mismatch before scoring the first feasible representative. Removing an extra singleton axis and transpose fixed the indexing. The enumerator, saved certificate, alphabets and assessment were unchanged. The corrected checker reproduces every orientation minimum and tie-breaking choice. No actual tensor observations were used for this assessment.
