# Which changes can safely coexist?

**The 2,167 selected changes preserved all 15,216 ordered expert choices on 16 protected prompts and every bit of the output logits. Combining all 3,051 individually admissible changes broke 8,265 ordered choices, including 3,264 changes of membership.** The graph identified 1,365 conflicting pairs. It caught an interaction that testing each change separately misses.

[Protocol and proof](ROUTES.md) at ac2c37179. [Results](ROUTE-TABLE.md). The CPU uses biases only for selection. It computes mixture weights from the original scores. Every subset of the 2,167 changes preserves the same ordered choices on those fixed traces, including all recurrent visits, by the pair argument. The complete selection and the overfull union were replayed on Inkling. The subset statement follows by proof. Exhaustive enumeration covered 3,584 combinations on 24 small fixtures.

This optimizes a specific additive preference for moving heavily or lightly used experts. The exact score exceeded the strongest greedy control by 91,787 units, about 0.22%. Edge prices certify that no feasible subset of the proposed moves has a higher score. They certify neither the quality of that preference nor the usefulness of the resulting changes.

## The limit is visible

On 16 other starting prompts the same selection changed the expert set at 18,444 of 50,304 positions and changed the most likely next token four times. The mean peak-to-average traffic ratio got slightly worse, from 10.5125 to 10.5127. There is **no load-balancing or specialist quality win**. Protection applies to the exact panel, arithmetic, shapes and checkpoint. Generalization to new prefixes needs a new check. Simultaneous access, interrupted writes and learning useful multiword programs remain outside this test.

Each packet occupies 12,740 bytes, including the library and mask. The graph with the optimality proof costs another 90,878 bytes. Compilation took 369 ms excluding trace collection. The two installation timings include setup effects and are single observations. Each inverse restored the entire checkpoint and the original factual logits. The recorded memory hashes cover the model. They do not measure workspace.

## Replay

Run in this directory. The standard-library verifier checks both packet checksums, selection masks, graph feasibility, optimality, the trace summary and restoration. It does not rerun the model or reconstruct missing traces from hashes.

~~~sh
shasum -a 256 -c --quiet ROUTES.sha256 ROUTE-RESULT.sha256 MEDIATION.sha256 MASK.sha256 CPU.sha256
python3 -B route_report.py | cmp - ROUTE-TABLE.md
~~~

For a fresh CPU capture, use [the pinned service](CPU.md) on the original train and development inputs and run `python3 -Bu protection.py NEW_EMPTY_DIRECTORY`. The solve in this capture used NetworkX 3.6.1 and NumPy 2.4.4. Compare individual [events](receipts/bias01/events.jsonl), both packets, the graph and model digests. Timing can vary. No blind items were opened.
