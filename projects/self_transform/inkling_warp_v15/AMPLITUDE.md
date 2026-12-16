# Do we need to vary the gain between passes?

The selected 101 schedule at √(3/2) strength changed one output relative to the original 111 run. A simpler explanation is that shifting a single scalar across all three visits suffices. This is a follow-up to [Arm V](VISITS-RESULT.md), chosen after its scores were known.

Run the identical saved correction on all 16 development cases under the original [Arm V procedure](VISITS.md). First replay e101 and require the exact output and active factual digests. Then use a **constant** recurrent gain of √(3/2) on all visits to match peak strength. Also try √(2/3), the mean over visits of the e101 schedule, so the total repeated signed displacement is the same. These two controls and the existing all-on original at unity, which matches total squared magnitude, remove three simple confounds. All outer gains remain fixed.

Either constant control scoring 16 native and 15 facts disproves any need for scheduling on this panel. Otherwise record only a difference from these controls. Do not tune scalars, run a new search or infer superiority on unseen data. There is no candidate serving claim.

Verify AMPLITUDE.sha256 and the Arm V worker inputs. Run `python3 -Bu amplitude.py NEW_DIR` with the unscored visits01 worker log already on the host. Cap 21 minutes, six threads, 52 GiB, one checkpoint. Regrade all three on Mars and run `python3 -B amplitude_report.py` on the receipts. No reserve access.
