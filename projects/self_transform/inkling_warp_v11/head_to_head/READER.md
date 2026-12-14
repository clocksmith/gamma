# Scoring integration after the final query fit

The first joint recount stopped before producing any report. Training panels contain their labels. The validation input for the model intentionally contains only the question and ID. The scoring fixture contained both labels and contrasts, so the reader had incorrectly expected the same schema in both places.

The replacement reader joins the existing public scoring manifest by group, split and ID. It rejects missing keys, leftover keys, duplicate keys and conflicting labels. The viewer consumes the same join. The test removes evaluation labels, reverses the row order and checks that the entire report agrees. It also exercises a contradictory answer and a missing key. The query trace check in [the primary script](../primary/verify.sh) now starts inside the query folder so the pinned local hashes resolve. No changes to questions, model, fits, individual margins, comparison rules or cutoffs.

[Earlier reader](https://github.com/clocksmith/gamma/tree/aaefde6a9d7c5135ca34e9e4b70e45a67743ee75/projects/self_transform/inkling_warp_v11/head_to_head) and its original digests in APP.before-join and INTERIM.before-join. The replacement hashes cover the reader and regression test. The original [plan](PLAN.md), FROZEN.sha256, underlying model locks and joint comparison formulas are unchanged.

Run `bash check_interim.sh` here for this subset and `bash ../primary/verify.sh query` for the individual logs. Set WITH_BROWSER=1 to exercise the local HTML report on desktop and phone widths with Playwright. The two secondary Walsh widths do not enter the comparison.
