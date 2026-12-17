# A saved lesson survived a new process and a visible chat turn

**On Jupiter a local user could teach Inkling after startup, undo the lesson, change it, save it and load it in a fresh process. Removing it left the visible conversation intact.** The file was 2,566 bytes. Rebuilding its working state took 2.57 seconds in the second process. Both processes used the same checkpoint, one at a time.

[Plan](PLAN.md) · [Build and terminal use](BUILD.md) · [Client](client.mjs) · [Fictional operator](trial.mjs) · [First recording](confirmed.zip) and [client transcript](confirmed.json) · [Second recording](reloaded.zip) and [client transcript](reloaded.json)

## A concrete change

The first operator defined two jobs after the model was ready. One asked about a pickup shelf and backing board at an art studio. The other checked exhibition copy. Neither the jobs nor their teaching examples were in the boot inputs. The print request was the same throughout.

> Can I swing by to get the large unframed orchard print next Friday?

| Point in the first session | Pickup shelf | Backing board |
| --- | --- | --- |
| Before teaching | No | No |
| After confirming one example | Yes | No |
| Undo | No | No |
| Redo | Yes | No |
| After replacement, revocation and approved reload | Yes | No |

The other job's recorded revision stayed the same during undo. Replacing a later confirmation after undo invalidated redo. The model also reproduced the second job's suggestion after removing the print lesson. Cancelling a proposal left both jobs unchanged. The client rejected stale and repeated confirmations, a damaged file, an incorrect approval, unauthorized requests and text containing a control token.

The second process defined the jobs in reverse order. It loaded only the approved print file. All three requests produced the same votes and evidence digest as the first process. One visible question and answer extended the fictional conversation from 3,000 to 3,064 tokens. After revocation the retained conversation matched a reconstruction from those visible tokens, including the exact scores of two fact probes. The shorter original conversation also recovered its original scores. The recorded expert bank passed its before and after digest checks. Both processes released every study history buffer.

## Operator cost

| Physical WebGPU on one AMD peer | First session | Fresh process |
| --- | ---: | ---: |
| Commands / expected rejections | 46 / 10 | 10 / 3 |
| Scheduled requests | 16 | 3 |
| Initialization through first ready message | 116.82 s | 118.09 s |
| Approved load | 2.578 s | 2.568 s |
| Advice requests, median | 1.146 s | 1.142 s |
| Visible question and answer commit, including advice | None | 3.098 s |
| Full client including final reconstruction | 229.13 s | 209.55 s |
| Peak device buffers | 21,235,000,656 B | 21,235,000,656 B |
| Peak sampled worker RSS | 1,133,752,320 B | 1,130,147,840 B |

The packet contains two examples, their correction readers and identifying metadata. It requires the matching model, runtime, questions, scope and a separately trusted approval. It can disclose its teaching examples. Revocation affects the active job and leaves previously saved files and committed conversation turns intact.

The operator was scripted. These two short jobs used a private Reploid scheduler and a real GPU. Advice ran on a separate job history and could not refer to earlier chat facts. Only the requested visible answer was committed. Neither a hidden answer key nor a claim about advice quality belongs to this test. For the broader [20-job accuracy comparison](../ledger/RESULT.md) use the separate stream. There is no public deployment or promotion.

## Verify both processes

Start one directory above this file. The checker binds each client transcript to its worker's checksums, enforces the ordering of every command, compares restored answers, and checks the final expert audit and history release.

```sh
shasum -a 256 -c -s owner/FREEZE.sha256
shasum -a 256 -c -s owner/RESULT.sha256
python3 -B records.py open owner/confirmed.zip /new/one
python3 -B owner/check.py /new/one owner/confirmed.json /new/first.json
cmp /new/one/audit.json /new/first.json
python3 -B records.py open owner/reloaded.zip /new/two
python3 -B owner/check.py /new/two owner/reloaded.json /new/second.json owner/confirmed.json
cmp /new/two/audit.json /new/second.json
```
