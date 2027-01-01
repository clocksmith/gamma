# Independent questions in one Reploid turn

[Measured results](RESULT.doc.jsonl) · [Numerical repair](WIDTH.doc.jsonl) · [Study and stop conditions](PLAN.doc.jsonl) · [Pinned inputs and code](FREEZE.sha256)

This is an open GPU experiment on four short questions. It uses the [existing review material](../preview/README.md). The branch code only runs in a derived research worker. It does not modify Doppler or the Reploid service. The portable files contain ordinary question text, token IDs and a checkpoint reference. The worker checks the whole bundle against a pinned SHA-256. A checksum alone would not establish authorship.

## What changes in a forward call

For a question at physical row `t`, its offset is `16 * floor(t/16)`. Its position in text is the stored context length plus `t` minus this offset. Attention indexes earlier keys and values in the shared history. Current keys and values begin at the question’s own offset. The same adjustment applies to position-dependent scaling of queries and relative bias. In both convolution kernels, a lag that crosses the start of a question goes back into the draft history. No attention or convolution slot is updated. The read completes before the next scheduler submission.

The 48 block visits and selection of eight out of 128 experts per layer use the original model. Each question gets an independent full output projection from its last hidden state. Omitting the question removes its effect. Normal prefill still writes its history. No sibling state, generated answer, or previous draft is used as a prompt. Only one private session owns this worker. It cannot safely serve concurrent users.

## Rebuild

Start with the [preview worker](../preview/README.md) after running its worker.py step. Set PREVIEW to its root containing worker/doppler. Choose a new absolute location for STUDY. As in the preview, use Python 3.11 or later with tokenizers and Node 22. The builder checks every file in the source closure before copying it.

~~~sh
shasum -a 256 -c -s FREEZE.sha256
python3 -B bundle.py "$TOKENIZER" "$STUDY"
cmp receipts/desk/inputs.json "$STUDY/inputs.json"
python3 -B build.py "$PREVIEW/worker/doppler" "$STUDY/worker/doppler"
cp ../step1/guard.mjs "$STUDY/"
~~~

Use the [Step 1 prerequisites and service checks](../step1/README.md) for the physical AMD peer. Stage only inputs.json, the guard and derived worker with its two pinned Node dependencies. Keep the original checkpoint in place. In the study directory with the service PID and MODEL set, run once using a free GPU lease.

~~~sh
flock -n .device node guard.mjs desk01 0 "$PROVIDER_PID"
~~~

Preserve the guard exit code in a text file called status next to the unmodified health, events.jsonl and monitor.jsonl. Replay with `python3 -B audit.py "$RUN"` from this directory, with RUN pointing at the returned measurement directory. A hash mismatch ends scoring without assigning zeros to missing answers. A data-integrity failure exits with an error. The executable question comparison never receives the answer key.
