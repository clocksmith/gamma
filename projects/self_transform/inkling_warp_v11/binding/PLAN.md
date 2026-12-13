# Two subjects in one report

This separate development study follows the retirement of the original four-policy panel. Its hypothesis is that deciding which facts belong to the subject being queried creates ordering errors even when the model can already combine the same facts in isolation. It cannot rescue the first panel. No task changes, cutoff changes, further resampling of this design, or use of either unseen set after an unsuccessful enrollment.

## Prior facts and change

In the original reports one contrasted fact changed and the subject stayed fixed. The model with eight demonstrations completed 14/16 disagreement pairs and 16/16 permission pairs. The unedited permission model also ordered 16/16. We now write one report about two subjects with opposite decisions. Two queries share that report verbatim. Only the subject in the final question changes. Disjoint role names across fitting and validation, and an equal number of YES and NO outcomes for each queried name, prevent perfect classification by a name alone. Each subject appears first equally often in each class. The same unit of analysis is a contrast pair. These different narratives cannot isolate a causal effect of binding alone.

Development stories use food, sport, hospitality and rail settings for fitting, and production, shipping and construction for validation. The separate author retains all unseen cases and keys. Only the manifest is in this tree. Subjects are named records, including people, objects and places. The four decisions, polarity and cell semantics are exactly those in [the original plan](../PLAN.md). No pair membership, identifiers or cell data enter the model. All 24 fitting pairs per task are scored on Q16 for a balanced fit-only intercept. Each of 16 validation pairs is scored separately under each of the four inference settings. The same ordered contrasts feed the paired lexical control.

## Frozen measurements

Use the unchanged independent score.py from the parent, unchanged two-site precision conventions, 512-token ceiling, six CPU threads and 65-minute limit after setup. Q16 denotes layers 17 and 23 output projections with per-row scales. Prompted arms get complete opposite-label demonstrations from the fixed fit indices in layout.json. There are 704 primary margins. Ordered means p > n. At a common threshold t a complete pair requires n ≤ t < p. The largest overlap over t is the increasing oracle bound, computed only for diagnosis. Score decreasing ceilings separately. Measure ordering and completion by each setting, the Q16 fitting intercept and the parent text baselines. Count gains and losses by pair. No treating case orderings as individual accuracy gains.

On **all four tasks**, each unprompted reference must order at most ten pairs and admit at most nine complete pairs at its best increasing threshold. Both four and eight demonstrations must complete at most ten. Failure closes the panel. The independent scorer has no path to an unseen file. No enrollment or fitting result can by itself establish an advantage over a deployment baseline.

The subsequent fitting, validation, compactness and confirmation gates in the original plan remain in force. A separate live training freeze is conditional on all four enrollment decisions. In particular the validation test requires an increase of four ordered pairs, three complete pairs over the higher raw increasing ceiling and six additional correct items relative to both calibrated and prompted alternatives. All four tasks must qualify. The specialist budget remains 512 bytes, excluding separately reported decoder and workspace. No unsealing, new live GPU work or model selection on a failed gate.

## Cheap role control

Replace each mention of the queried subject with TARGET and the other with OTHER before fitting the same two text classifiers. This comparator gets the public, finite name inventory, access to fitting labels, and access to fitting pair membership for the contrast classifier. Its prediction uses one text at a time and no cell codes. Score even if the enrollment gate fails. This is an intentionally strong, task-specific rewrite and cannot alter the enrollment threshold. If the rewrite repairs the ordering, the new task may require only a change in how a name is represented.

The fixed name inventory is for development. The 216 independent cases have different identifiers. A future confirmation would require a separate, frozen name recognizer or an explicitly charged list of subject names available to every arm. No blind case or identifier was used here.
