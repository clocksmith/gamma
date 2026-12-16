# Choose a reading depth from fitting examples alone

**Block 6 looks good in aggregate but loses four general answers. Would the fitting data reveal that risk before deployment?** This question follows [the measured depth curve](READ-RESULT.md). It is a conventional validation baseline on known development domains. It does not fit an autonomous editor, a task router or the prohibited five-desk selector.

Split the original eight fitting requests per action into four consecutive pairs in the original hash order. In each fold train [the linked decoder](RANGES.md) from zero on the other 192 fitting requests for six and 48 blocks independently. Permit only the field names in those 192 examples. Score all 64 excluded complete calls. Per domain, choose the higher total across the four folds, with ties going to the cheaper six-block read. No overrides, calibration or additional thresholds. Apply this decision to the two recorded full fits for all 128 open evaluation requests. Give every method the correct domain.

Require at least 61 correct calls, no domain losing more than one net correct call against block 48, and at least 25% fewer nominal block visits under equal request weighting. Failure closes this rule. A pass warrants pricing, including the cost of both training and selecting the programs. Count gains and losses. This is not measured latency and it does not establish equality on every input. No weight change or handling of private requests.

Check READ-FOLDS.sha256. Run python3 -B read_folds.py OPEN_DIRECTORY FEATURES READ_FOLDER twice on Mars, one numerical thread with a six-minute limit per run. Require identical bytes. Store the indicators as receipts/read-folds.json and recount with python3 -B read_folds_report.py. No model execution or reserve data.
