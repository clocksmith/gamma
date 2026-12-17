# Technical audit before the study

The [first check](PREFLIGHT.md) mixed up shuffled jobs. On the second attempt the loader rejected the corrected practice input digest before model setup, as the original digest was compiled into the worker. This is a correction to the statement that the launcher could stay identical. The failed launch returned 1 and its stderr digest was `b0fdc910849a2df64188263933427ce77e906ef76ece4242107a4c454e81d442`. Both failures remain recorded. Neither is an accuracy observation.

Keep the two practice jobs with matched corrections and [compile the new practice input digest into that launcher only](practice.py). Verify the input, embedded hash, closure and full set of jobs on every round of all four queues locally. The [practice worker](receipts/practice/smoke.sha256) differs only in that embedded digest and its closure manifest. All three scored launches use their original workers and inputs.

The two setup failures leave the regime unchanged. All 20 jobs still have 16 feedback items and eight unseen evaluations each. The existing constant control plus the exploratory margin gives 45 + 8 = 53 of 160, and all three size budgets remain intact. Reassess with the stronger controls after measurement. No scores inform this repair.
