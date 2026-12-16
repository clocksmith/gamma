# Validation shortened the one domain that lost four answers

**The fixed depth choice got 56/128, below always using six blocks (61) or always using all 48 (60).** It shortened general requests alone. The [stopping rule](READ-FOLDS.md) fails on all three criteria. Keep this result as a warning against inferring when to compute from one aggregate comparison.

[Fold counts and open results](READ-FOLDS-TABLE.md) · [Eight fit records](receipts/read-folds.json) · [Depth controls](READ-RESULT.md)

On the 48 general training requests, six blocks got 26 right under cross-validation and full depth got 25. On the open general requests that direction reversed, 14 versus 18. The policy fixed one and broke five complete calls relative to full depth. Its nominal block count decreased by 16.41% with equal request weighting. This count excludes differences in request length, traffic and reuse. There was no live speed measurement.

The choice only used fitting predictions with each request excluded. The comparison was designed after seeing the original open depth results. It cannot serve as independent confirmation. The result rejects this ordinary selection rule and leaves the earlier observations unchanged.

The repeated fitting and grading processes on Mars took 17.99 and 17.63 seconds and peaked at 807,501,824 and 806,977,536 resident bytes. The emitted byte streams matched exactly. Feature acquisition and full-data fitting were already paid for in the [original experiment](READ-RESULT.md). Check READ-FOLDS-RESULT.sha256 and run python3 -B read_folds_report.py. No reserved data or live tools were used.
