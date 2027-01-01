# On one real distribution no four-word table can hit the chosen target

The [earlier study](../phase_groups/README.md) aimed to save a million changes relative to the best independent-coordinate group product in **every** combination of four public Inkling programs. On combination A, charges averaged over the 16 common label shifts can improve by at most **753,480.3125 words** under the same geometry. Our learned table saved **753,295.25**. Its remaining possible improvement is at most **185.0625 words**. No choice of nonlinear function within this class could reach the original target.

[Hypotheses](PLAN.doc.jsonl) · [Why prices give a bound](PROOF.doc.jsonl) · [45 fitted functions and bounds](TABLES.doc.jsonl) · [Independent reconstruction](REPLAY.doc.jsonl)

## What counts as the same problem

Keep the observed ordinary merges, local four-word groupings, shape classes, missing-neighbor rules, one-step movement, uniform label shifts and byte allocation. Give each shape of each active state its own four-word decoder with no price for choosing or storing it. Every decoder must cover all possible starting words and every command. It can use a nonlinear lookup or two conditional quarter turns. Each output class in its partition must satisfy the coverage constraints. The verifier enumerates those possible classes and checks an integer inequality against every one. The unrestricted lower bound and the exhibited table enclose the best possible movement. The certificates do not establish exact equality on any of the 15 combinations.

Across all 15 states, the fixed scheme sits within 0.091% and the state-specific fitted schemes within 0.00177% of the optimum in this problem. The fitted method reached the million mark on 14 states. Using the same **86 bytes learned on A** reduced changes against the original fixed scheme on every other combination as well. These observations share both the arrays and prior design choices. They demonstrate reuse on known starts. There is no independent test of transfer to a new model.

The [actual deployments](../phase_fleet/README.md) use unshifted adapter bytes and a common header. Their individual costs differ. A larger block, another allocation, variable precision, a controller that sees the starting values, or a different motion constraint changes the problem. The [longer-path experiment](../phase_stream/PLAN.doc.jsonl) takes one of those directions.

## Repetition and cost

The first run stopped after 30 completed price tables. The Python binding was repeatedly retrieving the full solution vector. The [second attempt](RESTART.doc.jsonl) fetched it once per solve and reproduced every earlier non-timing, non-memory field. The complete solve took 107.781 seconds. We charged another 300 seconds for the partial run. Neither computation used any new language-model query. These choices are answers to the finite placement problem only.
