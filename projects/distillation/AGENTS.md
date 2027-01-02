# Distillation

Follow [Gamma's instructions](../../AGENTS.md); [README.md](README.md) routes
translation, embedding and WGSL work. Local `pyproject.toml` selects CPU controls.
Preserve the `projects.distillation` namespace and source-adjacent dataset, run,
schema and script paths. Keep training/evaluation separate from report rebuilds.
Each study owns its mechanism and frozen promotion/evaluation contract. Packaging
or passing decision tests does not authorize compute or select a checkpoint.
For hybrid program-plus-weights studies across translation, embedding, WGSL, and
RL lanes, follow [cross_lane_hybrid_contract.v1.json](cross_lane_hybrid_contract.v1.json)
(full `B_sys` and empirical `p50`/`p95`/`p99` `T_req` ledgers, safe abstention,
dual RL ledgers, and existing frozen-contract precedence; validate with
`python3 tools/check_hybrid_contracts.py`).
