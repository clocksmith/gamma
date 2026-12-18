# Replaying the readout matrix on a different CPU

**The Mac and Linux replays gave identical ranks for all 2,400 priorities, the same 600 selections across ten policies, and identical adoption decisions and final answers.** Recomputing derived values on Linux changed the last few digits of some scores. Both original worker observations and policy locks remain unchanged.

Run `python3 -B check_other_host.py` from this directory. The [family check](../check_inkling.py) includes it. For the original bit-for-bit comparison use [the frozen verifier](REPLAY.md) on the original scoring platform.

## What can differ

| Comparison | Mac with Python 3.13.2 | Linux with Python 3.14.4 |
| --- | ---: | ---: |
| Derived feature coordinates different from the Mac record /7,440 | 0 | 1,544 |
| Computed priorities different from that record /2,400 | 0 | 666 |
| Largest absolute difference | 0 | 5.83e-16 |
| Changes in ranks, decisions or scores of complete answers | 0 | 0 |

The [additional comparison](check_other_host.py) permits at most `1e-12` absolute difference when recomputing derived coordinates and priorities across hosts. Every raw margin, priority sign, rank and decision must still match exactly. A change in ordering fails even when both requests would still receive calls. The [tests](test_other_host.py) exercise that case and reject altered observations, selections and adoptions.

The portable check reuses the original teaching code and requires exactly the same fitted parameters. It recomputes all actions on the evaluation data before consulting either recorded list, then regrades the newly computed actions. It checks the full score report and both cost ledgers exactly. Descriptive summaries of recorded forecasts use the original forecasts. The independent Python scorer and Node reconstruction still run. Both the offline inspector and the two-model replay must match their committed records. No model is loaded and no original data file is rewritten.
