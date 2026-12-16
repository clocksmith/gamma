# Preserving the prompt lost all fifteen successes

**The 3,160-byte expert correction solved 15/16 functions when active throughout and 0/16 when activated at the last prompt token.** The cache rows from the earlier prompt matched the ordinary model and all fifteen reference facts remained correct. Do not proceed to the other two orders.

[Fixed rule](TURN.md) · [Replay](TURN-TABLE.md) · [Original active program](BLEND-RESULT.md) · [Paired scores](receipts/turn01_turn1.score.json)

An additional translator raised the delayed program to 8/16. Every generated text changed relative to the original active expert program. Only native answers qualify. This reinforces the [attention result](ONSET-RESULT.md) on these same development inputs. It does not establish that every specialist must inspect the whole conversation. It rules out this activation point for this particular program and quality target.

The intervention affected routing and mixture probabilities at the final marker and throughout generation. The equality check concerns the earlier history. It cannot qualify a cache containing intervened tokens for arbitrary reuse. This was a CPU diagnostic with one resident model, no live conversation and no changes to production. The model and probe hashes returned to their original values. The six-thread run took 189.3 seconds. Check TURN-RESULT.sha256 and run python3 -B turn_report.py turn01 - on the recorded open receipts.
