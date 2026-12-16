# Can a different readout recover the missing word evidence?

**On 3,855 training words, the mean direction accounts for 84.7% of normalized second-pass energy and 43.5% of third-pass energy.** The sixteen most energetic second-pass coordinates contain 77.8% at that pass and 22.6% a pass later. Different ranks of the sixteen largest coordinates at each pass give 77.8% and 24.3%. This suggests a specific failure of the earlier reader. It may have used a poor scale for the differences between words. Only this inspection on training inputs and the [previous results](CELLS-RESULT.md) motivated this screen.

## Interventions

On the original [word splits](WORDS.md) use the recorded forward states after 18, 30 and 42 blocks. No new neural passes. For x of length 48, subtract its projection on the **training mean** and renormalize. Store the mean as 2,304 half-precision coefficients. This correction acts only at the newly fitted classifier. The original embeddings and computation remain untouched. No invertibility of discarded information is assumed.

Compare raw, removing the 16 highest energy training coordinates, clipping each at ±1, subtracting the training mean, and dividing by the sample standard deviation per coordinate (floor 0.0001). For visits two and three also try subtracting the previous length-48 vector for the same word and subtracting just the projection on that vector. These latter two require an extra 9,216 bytes per word between visits in this representation. All transforms restore length 48. Every arm uses a **new** classifier with the exact quantizer and optimizer from tag.py. None can change the bound on mixtures with the frozen classifier.

## Decision

Use 256 training documents and 64 validation documents. At each depth choose first by validation word count, then whole sentences, smaller cross entropy, smaller file and earlier listing in carrier.py. Score these three choices and the fixed second projection, second raw and third raw on the known 80 development documents. Keep every packet. Compute an advantage over the selected third-pass head only if both words and exact sentences match or improve. To credit projection specifically require this result for the projection, 50 more validation words than the second raw head and a win by ten validation words over each cheaper second-pass alternative. Prefer a simpler explanation on a tie.

Check the three original validation counts and the previous third-pass classifier and development score exactly. Neither the intervention nor the observed intensity of a few coordinates proves why a third visit changes the original decisions. Even a faster encoder could lose to a conventional tagger outside the model. This cannot qualify a new task.

## Recount

Check CARRIER.sha256 and WORDS.sha256. Source the existing CPU environment. Allow six threads, 4 GiB, five minutes, 4 MiB of new results. Run `python3 -Bu carrier.py ../words01 NEW` with the recorded forward feature file on the worker. No dev keys on that worker. Copy events as receipts/RUN.jsonl and all .car files with RUN_ prefix. On Mars use `python3 -B carrier_report.py RUN select` before grading the named predictions with score_words.py into receipts/RUN_NAME.score.json. Check program hashes and grades with `python3 -B carrier_report.py RUN`. No reserves.
