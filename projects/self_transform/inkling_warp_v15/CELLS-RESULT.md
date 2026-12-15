# Fixing the old mistakes still cannot buy back the missing pass

**The most favorable mixture of the first two states can score at most 644/959 with the original word classifier and its norm bound. The third pass scored 748/959.** Letting the mixture grow to any magnitude only raises its ceiling to 722/959. Each word gets its own real coefficients, chosen with knowledge of the correct answer.

This closes a loophole in the [earlier 175-loss result](SPAN-RESULT.md). In principle losing some good answers could be harmless if the shortcut fixed enough errors elsewhere. Here are all the recoveries that even this oracle can achieve.

| Allowed input to the original classifier | Original successes retained /748 | Old errors corrected /211 | Lost | Best total /959 | Whole sentences /64 |
|---|---:|---:|---:|---:|---:|
| Actual third-pass state | 748 | 0 | 0 | 748 | 1 |
| Any mixture within radius 48 | 573 | 71 | 175 | 644 | 0 |
| Any mixture at any magnitude | 614 | 108 | 134 | 722 | 0 |

The disk gives each word **at least** as much latitude as the actual normalization. The plane removes even that restriction. Both are sets of real inputs. A usable predictor also has to discover the right coefficients without seeing the answer. Neither row represents a deployed predictor.

## What to change

Changing only the scalar coefficients of the two earlier states cannot match the third pass's total on this validation set. A successful replacement must change the decision map or supply directions outside the plane. Refitting the ordinary classifier at the second visit already raised its total from 310 to 624. That is still 20 words below the disk oracle. The stronger proposal that the refitted classifier beats even the oracle therefore fails.

This does not show that a third visit is necessary for all taggers. It gives no bound for the four-state [coding shortcut](SHORTCUT.md) followed by six nonlinear blocks. No speed, blind generalization or specialist ranking claim follows.

## How the ceiling was checked

The [secondary comparison](CELLS.md) was pinned at 0bec38abe4. It solved every word and class pair with integer arithmetic before joining validation labels. Every favorable tie outcome was also attainable with a strict margin on the corresponding disk or plane. A separate variable elimination gave the same unbounded decisions. The disk calculation found the same 276 unreachable third-pass decisions as the previous certificates. Two full runs gave identical geometry, feasible-set and score hashes.

The public [table](CELLS-TABLE.md) can be regenerated from the 384,525-byte compressed projections in [the receipt folder](receipts/cells01/). The file contains dot products, per-word Gram statistics and the predicted third-pass class. It carries no words, validation answer key, raw hidden vectors or extra model weights. The public replay resolves all 16,303 membership questions. Checking which memberships correspond to true tags also needs the private validation inputs used for [the original replay](SPAN-RESULT.md).

~~~sh
shasum -a 256 -c --quiet CELLS.sha256 CELLS-RESULT.sha256
python3 -B cells_report.py | cmp - CELLS-TABLE.md
~~~

With the verified private inputs and a new empty output directory, use the following commands. The grade file includes a digest of the uncompressed geometry, independent of compression library differences.

~~~sh
python3 -B cells.py "$ROOT" "$NEW"
cmp "$NEW/grade.json" receipts/cells01/grade.json
~~~

The two [measured runs](receipts/cells01/clocks) took 12.68 and 12.25 CPU-host wall seconds, with peak RSS below 27 MiB. The original model capture is a prior cost.
