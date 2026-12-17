# A private lesson session

**Give a running Inkling two questions, show it examples, then keep or revoke what it learned.** This local research client uses the [revision book](../book/PLAN.md) in a private Reploid scheduler. The model sees a job and its corrected examples when deciding. It does not use unrelated conversation facts to answer those questions. The session may add a visible question and answer to a separate study chat. Each job in a pair runs independently.

There is no listener, peer endpoint or installation step on a production service. Use one trusted local operator with fictional examples. A scope label helps avoid accidental imports. Access control depends on the local process and file permissions. Files include recoverable examples. Removal drops the active lesson and its in-memory revisions. It leaves exported files and any visible conversation turns intact. A saved file carries the current version only. Losing its approved digest or changing the scope or questions prevents reinstallation.

## Reproduce the package

Start in this study directory, one level above `owner`. Use the full history build from [book](../book/PLAN.md) for `BOOK`. Use [Doppler 0a385b086](https://github.com/clocksmith/doppler/commit/0a385b086b8e140518d4a41f6427953b10849bca) for `DOPPLER` and the matching checkpoint directory for `MODEL`. The build enforces the two pinned tokenizer source hashes. The earlier observations used precomputed tokens. Their inputs and builds remain unchanged.

```sh
shasum -a 256 -s -c owner/FREEZE.sha256
python3 -B owner/build.py "$BOOK" local "$DOPPLER"
cmp local/transfer.sha256 owner/smoke.sha256
node owner/parity.mjs local/worker/doppler "$MODEL" "$BOOK/inputs.json"
node owner/test.mjs local "$MODEL"
node owner/terminal-test.mjs local "$MODEL"
node owner/transport.mjs local "$MODEL"
```

The parity check uses the 480 public item encodings and 20 job headers. They never enter the new worker. The other three tests use simulated tensors, the real tokenizer and real scheduler. One tests the interactive front end. One passes messages through two processes in both directions. Neither needs a device.

## Run on the designated study machine

Use the same pinned WebGPU installation, model, ownership, exclusive lease and service guards as [the previous worker](../resident/PLAN.md). Leave the production process running. From the private build directory verify `transfer.sha256` and the worker closure, set `MODEL`, use a new output name for each process, and supply the verified process ID of the protected service. The zero argument selects the private practice path. The parent checks the lease, service and memory. Only the two scripted modes save a client transcript, with fictional content. The first creates two small teaching histories after startup. The second reloads one of them.

```sh
umask 077
sha256sum -c --quiet transfer.sha256
(cd worker/doppler && sha256sum -c --quiet closure.sha256)
flock -n .device /usr/bin/node client.mjs desk01 0 "$PID" trial
flock -n .device /usr/bin/node client.mjs desk02 0 "$PID" reload desk01
```

Capture each command's exit status separately. Accept zero and the corresponding health file only. Check the two client receipts alongside the worker events with [check.py](check.py). All paths in the study archives are relative.

To try a separate interactive session, use `flock -n .device /usr/bin/node client.mjs desk03 0 "$PID" terminal` in the same guarded environment. Wait for the initial model load. Give the library a lowercase name, add a job ID, title and two different questions. A blank job ID ends setup. Use **teach** to preview a decision, then supply the two answers yourself. Use **ask** to see what Inkling would recommend. By default it uses the examples alone and displays optional corrections separately. Use **undo** and **redo** to revisit one prior version. **Save** creates a private file and prints its digest. **Forget** revokes the selected job. **Enable** restores an empty job. **Load** needs an empty job, the file and the approved digest. Choose **exit** to run the final verification. A forcibly terminated run cannot provide the verification receipt.
