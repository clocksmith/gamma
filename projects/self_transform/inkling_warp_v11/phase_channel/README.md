# Learning sequences of quarter turns before measuring real placements

The 16-state phase method qualifies for the separate [physical test](../phase_stream/PLAN.doc.jsonl). In two **generated** distributions it projected 168,547,898 and 177,433,518 changes. The latter cost is 9.87% below the lower bound for any decoder receiving one binary observation per position under uniform independent demand. A weaker conclusion follows against competitors with more observations. The multilevel control needed only 35,436 more projected changes on the broad distribution and fewer on the centered one. The additional nonlinear coupling lost to simpler phase transitions on both distributions at both widths.

[Rate question](PLAN.doc.jsonl) · [Information bound](PROOF.doc.jsonl) · [Equal-budget fits](TRAIN.doc.jsonl) · [All results](TABLES.doc.jsonl) · [Reconstruction](REPLAY.doc.jsonl)

## What was learned

Each code has eight successive coefficient sets. Given a required sequence of digits, a dynamic program selects a minimum-cost path through the available states. We trained each coefficient sequence by 96 finite evaluations of this exact path objective at each of 16 and 64 states. All ten fits used the same generated training legs. The 64-state phase sequence has the best worst-profile projection at 167,653,135. The rule picked the smallest qualifying memory before considering cost within it, so the program going forward uses 16 states. The discrete fits use neither model inference nor the four adapters as training data.

## Scope of the binary comparison

For an independent, uniform 572,007,200-bit request over 644,087,808 unchanged starts, the certified lower bound is over 196,865,817 changes. It applies even if the binary decoder gets the starts for free. A multilevel observation can distinguish which neighbor was used. No such distinction is available to binary parity. Each distribution has 2,048 evaluation legs. A projection from finite generated samples cannot establish a bound on the actual adapter files. Any advantage over the strong binary reference, a competing nonbinary decoder or the earlier four-word method still requires the physical comparisons.
