# Does the direction learned from different starts actually carry behavior?

The three trained value projections moved their **input** factors in similar directions, even though the corresponding full edits had little weight-space overlap. The comparison was made after inspecting development outcomes. This follow-up separates a useful reading operation from an incidental effect of training. It cannot qualify a new task.

## Interventions

Use the first of the [three fits](BREADTH-RESULT.md). Leave queries, keys, routers and the rest of the network unchanged. Write r times a scalar read from the value-projection input x. Apart from raw, allow every candidate one best scalar per layer, using only the 16 training pairs and their normal causal prefixes. One scalar is shared over the repeated visits to that physical layer. Recover each initial vector from its original packet and match the training log. In the notation below u and v were initial factors, r and g final factors.

| Arm | Output direction | Scalar before the layer gain |
|---|---|---|
| raw | r | x·g with original gain |
| seed | r | x·v |
| move | r | x·(g−v) |
| swap | r | x·(g₂−v₂) from a different training run |
| roll | r | x·roll(g−v, 1151) |
| bias | r | 1 regardless of x |
| sign | sign(r) | x·sign(g) |
| direction | sign(r−u) | x·sign(g−v) |

Use the exact causal trunk of the full first fit to gather training inputs X. For output direction w, read vector s of responses across rows, and site gain a, the least-squares gain is a × ⟨r,w⟩ / ‖w‖² × ⟨Xg,s⟩ / ‖s‖². This is a calibration on the original path. A candidate can change its own subsequent inputs. Measure both local projection and actual generated functions. Equal local errors do not imply equal behavior.

The last two programs stand alone. Use positive for ties and pack the signs into 128 + 288 bytes. Twenty-four signed 16-bit gains share one base-two exponent. Include it in an eight-byte header. Add 32 bytes for SHA-256. Total **504 bytes**. Generate from the decoded file with no initialization, trainer or other weight program needed. Its FP32 expansion uses 13,408 bytes for the two vectors and gains. The other six conditions are diagnostic interventions. Report acquisition, training and calibration costs separately from delivery size.

## How to decide

Use native completions and the original retention rule. To call movement transferable, raw, move and swap must all reach at least 15/16 and retain 15/15, and the weaker of move and swap must exceed the best of seed, roll and bias by three complete functions. If bias ties, try the simpler constant. If seed ties, the learned direction is unnecessary under this calibration. If raw itself fails, this particular projection of a 72-site edit fails the sufficiency check. Do not generalize from that failure to the full model.

A usable binary export needs at least 15/16 and all original facts. A benefit from removing initialization also needs two more correct than ordinary sign at equal retention. No extra bit budget, search or alternative gain fitting after seeing this result. Either exporter is a small additive edit. A win here would still need comparison with a directly trained quantized rival, ordinary code, warm examples and other matched controls on new tasks. No claim of unique in-place leverage or a new rung.

Check ISOLATE.sha256 and the original [CPU protocol](SMALLFIT.md). In that environment run `python3 -Bu isolate.py NEW_DIRECTORY`. Maximum six threads, 52 GiB RSS and 45 minutes. No gradient updates. Send only predictions to the existing Mars grader. Verify all restored checkpoint and probe hashes and reassemble both packets via `python3 -B isolate_report.py isolate01`. No blind data.
