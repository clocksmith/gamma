# One approved lesson can serve different histories

**All four learning methods exported identical project files on the two practice jobs. Removing a partner recovered the surviving project's solo answer, with matching history, logits, internal observations and routing.** Starting from a joint history took about three seconds per removal. Retaining both independent histories took about a quarter of a second. This is a check of the implementation on rehearsal items, with no quality ranking.

[Plan](../PLAN.md) · [Device comparison](costs.json) · [How the worker was built](../BUILD.md) · [Scorer](../labels/score.py) · [Correction to the file check](../device/NOTE.md)

## Observations on Jupiter

One owner supplied two examples in each of two unrelated jobs, book repair and photo curation. The worker then saw one new item per family and repeated it. The learning workers removed project B in the first family and A in the second. They recovered the survivor from its private history or its independently saved and approved examples. Retrieval also built a complete solo history on removal to give the same post-removal behavior for this test. That is a measured strategy, not a necessary cost for every retrieval implementation.

| Recording | History after feedback, bytes | Two later requests, input tokens | Remove B then A on different jobs, seconds | Full process, seconds |
| --- | ---: | ---: | ---: | ---: |
| [Separate histories](practice-alone.zip) | 366,344,736 | 84 | 0.254 and 0.245 | 142.94 |
| [Both questions in one history](practice-together.zip) | 335,884,528 | 50 | 2.924 and 3.093 | 159.11 |
| [One set choice](practice-set.zip) | 333,117,624 | 42 | 2.991 and 3.003 | 138.82 |
| [Without demonstrations](practice-plain.zip) | 290,242,192 | 123 | No lesson | 132.25 |
| [Retrieve earlier examples](practice-retrieve.zip) | 290,242,192 | 220 | 3.041 and 3.063 | 146.57 |

All four learning methods wrote 1,874 bytes in four files. Each run used the same 3,000-token conversation and peaked at 21,235,000,656 tracked device bytes. The history figures are separately retained host buffers including the shared conversation. They can overlap with other counters on unified memory. They exclude model weights, observation logs and the portable files. The token column counts input to the two later recommendations, excluding teaching, repeats and the partner test. The process times include startup, verification, recovery and exit. With this little measured work the process times depend heavily on loading the model and reading the conversation. No general speed estimate follows.

The physical check covered unit and local recall, all 48 block visits per measured input token, repeat identities, complete snapshots and expert hashes. No service GPU time was observed over the monitored request intervals. The shared chat was left unchanged. The surviving lesson checks do not test a new committed conversation turn. No prior reserve was used.

## Replay

Use the five input directories built from [the pinned rehearsal sources](../BUILD.md) at `$OUT`. In the parent directory run

```sh
shasum -a 256 -c practice/RESULT.sha256
shasum -a 256 -c device/FREEZE.sha256
python3 -B runner/test_contrast.py
python3 -B practice/replay.py "$OUT"
```

The local checks read and hashed the original files and float buffers. Each public archive carries the transcript and evidence hashes, with an exact regeneration check on the derived audit. These are offline checks, separate from independent execution on a second peer.
