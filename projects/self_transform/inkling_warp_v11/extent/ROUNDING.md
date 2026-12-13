# One extra check before measuring

An integer-merged low-rank update usually has higher real rank than its factors. Give the comparator unrestricted real factors of rank at most four, followed by independent nearest-integer rounding on the same fixed row grid. No clipping, wrap, extra residuals, changing row scales, or second round. Include any tie rule. Keep the original thresholds for the unrounded test unchanged. This extra bound has no promotion threshold.

With row peaks p in units of 2⁻²⁴ and target energy T as in PLAN, the sum of squared rounding errors is at most 2n Σ p² / 4 in the same units as T. Subtract the square root of that quantity divided by T from the real relative error bound, clamping at zero. This follows from the reverse triangle inequality. This comparison is at the level of stored Q16 changes. It does not address per-token arithmetic, training or adaptive re-fitting of scales.

The displayed floor is rounded down and the penalty rounded up to parts in 10¹². Check these with independent integer inequalities. No task data enter.
