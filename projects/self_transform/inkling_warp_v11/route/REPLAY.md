# Repeating the joint readout comparison

The unmodified independent [scorer](joint_score.py) uses the same decisions, IDs, hit definition and class counts as the preceding [experiment](../bithead/PLAN.md). It applies a single family correction to both treatments. No examples are reclassified after assessment. All records in this study are development data.

## From receipts

Run `bash verify.sh`. The standard library verifies the labels, rankings, hashes, corrections, candidate choices, transition chain and tables. For the numerical fixtures add `WITH_TENSORS=1` with NumPy and PyTorch installed. The model-free replay checks the reports against their inputs. Reproducing the logits requires the model.

The [interactive report](readout.html) contains the request indices and class predictions. Open it locally in a browser. It uses no network services. To verify all 52 interactive comparisons against the two independent prediction files, run `PYTHONPATH=../bithead python3 -B reader_check.py` with Playwright and Chrome available.

## From the checkpoint

On the same CPU host, first [reproduce BF01](../bithead/REPLAY.md), leaving its run directory intact. Set FIRST to its absolute path. In a second empty scratch directory with the same STUDY and MODEL variables run

~~~sh
src="$STUDY/inkling_warp_v11/route"
bash "$src/stage.sh"
python3 -B source.py corpus
bash fq/start.sh
cmp runs/predictions.jsonl "$src/runs/predictions.jsonl"
cmp verdict.json "$src/verdict.json"
~~~

The second launcher regenerates the entire feature set. It checks each shared-prefix batch against the first process and replays both sets of predictions through the independent scorer. Hash comparisons are specific to the recorded model, CPU kernels, library versions, arithmetic and batch layouts. On other computers record all mismatches.

## What the packet contains

The [codec](../fold/foldcode.py) uses 18,432 indices, a 32-byte header bound to the clean rows and a 32-byte digest. Decoding maps one byte to an eight-element vector. The zero vector and 240 E8 choices are fixed. The [shared runtime](live.py) retains both packets, an active-state indicator and three row digests (96 raw bytes). FQ01 stores its clean information as small residuals in the active int16 values. The same live words must be interpreted according to the current mode. No clean copy of the edited rows is passed to undo. An immutable packet, exclusive write access and a working process are required. Power loss and interrupted writes are outside the test.

The original model, task labels, response token list, decoder code and generated table are shared costs. Individual transitions use temporary decoded indices, a row of 2,304 elements and integer work arrays. The implementation uses a temporary float view for readout. Offline fitting, validation features and an external equality check require additional workspace. See [the accounting table](TABLES.md) for elapsed time and process memory. Setup for external E8 covers expansion of its uncoupled packet, while in-place setup covers validation and installation. A one-time cost cannot be read as a per-token charge.

The transfer corpus stays closed under the owner's four-task confirmation gate. Neither the chosen letters nor the 64 destinations define an unfamiliar policy learned by the recurrent core.
