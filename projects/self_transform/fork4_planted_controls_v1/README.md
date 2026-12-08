# Four-arm fork with planted controls (Self-Transform v2)

A reusable protocol for asking whether a self-improving system's gain comes
from a better improver or from extra training, and a planted-control study
that measures how often each comparison design detects a real improver gain
at a fixed false-positive rate.

- `fork4.py`: protocol library (unit runner, the four published-style designs,
  sign-test decision rule, cross-fitted equal-false-positive power, ground truth).
- `digits_setting.py`: handwriting setting (UCI optdigits, data read from
  `../writer_digits_three_arm/data/`).
- `secant_setting.mjs`: secant setting (two synthetic families), importing the
  pinned operator from `../self_transform_secant_regen_v1/` unchanged.
- `run_digits.py`: parallel digits unit runner.
- `test_fork4.py`: CPU checks, `python3 -m unittest test_fork4` from this folder.

The frozen protocol, its SHA-256 and the write-up live in 256one under
`private/papers/self-transform-matched-state/v2/`.
