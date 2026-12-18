# Exact decisions on different hosts

**Every consultation flag matched on the recording host and a second computer.** Re-evaluating the same priority formulas did not give bit-identical floating point values across platforms. Keep the physical comparison, its native replay and the cross-platform check separate.

## Recording and qualification

Linux x86-64 with CPython 3.14.4 ran each request twice on the same physical CPU model. The [frozen comparison](compare.py) requires exact agreement of the corresponding observations, priorities, read decisions and winners. A discrepancy aborts the worker. The [original verifier](verify.py) also requires exact equality when recomputing priority scores and tangent bounds from the log. Use the [original procedure](REPLAY.md) on the recording platform for that check.

The first Mac scoring attempt failed the exact comparison before writing a choice. We kept the raw worker output intact and used the original Linux host and frozen code for the selection lock. The [choice receipt](evidence/choose-time.json) records that host. The Mac independently reproduced all 2,400 consultation flags across the five policies before the helper stage.

## Replay elsewhere

```sh
python3 -B -m unittest -v test_portable
python3 -B portable.py
python3 -I -B check_bounds.py
```

At either intermediate lock pass `local` or `peer` to the second command. For the full replay it also rebuilds the offline inspector and checks its bytes. These checks require no models.

On an ARM Mac with CPython 3.13.2, 426 of 826 recomputed priority values and 125 of 480 upper bounds differed from the original logs. The largest absolute differences were `3.89e-16` and `2.22e-16` respectively. These are derived scores, separate from the model's answer gaps. The [70-digit calculation](BOUNDS.md) put the nearest possible skipped score more than 0.00099 below its batch cutoff.

The [portable entry point](portable.py) temporarily selects a different comparator in the offline replay process. It checks that the original two paths agree **exactly** on each observed priority, that the recorded bounds cover all full scores, and that every omission lies below the cutoff. It then recomputes scores for both paths using local math, with an absolute limit of `1e-12` only for differences between platforms in these derived scalar scores and bounds. It runs the original strict comparison on the recomputed pair. It returns the untouched original records for further checks. The adapter cannot change any request, model observation, order, selection, adoption, answer, timing, digest or verdict.

The [tests](test_portable.py) reject divergent scores between recorded paths even at `1e-15`, excessive drift across hosts, altered model outputs and reordered winners. This additional check cannot qualify a failed physical comparison.

## Supplemental forecasts

The [forecast summary](evidence/value.json) was computed on the Mac after grading. The exact standalone check is `python3 -B value.py` on that system. The portable entry point additionally checks this file. It requires exact counts and realized gains, with the same cross-platform scalar limit for sums of predicted gains and mean squared errors. The largest difference in any of these aggregates between the two hosts was `2.67e-15`. Neither forecast diagnostic is part of the registered quality or timing criterion.
