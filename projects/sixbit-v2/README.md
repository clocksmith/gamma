# Six-Bit v2

Code and receipts for the Six-Bit v2 study. The paper-side claim card, protocol and results live in 256one `private/papers/bits-sixbit-capacity-and-certificates/v2/`.

- [veripb_export/](veripb_export/TRANSLATOR.doc.jsonl): faithful translator from Six-Bit rank and defect-tree certificates to VeriPB proofs, with its validation and scaling receipts.
- `harness/`: the shared resource wrapper and per-arm runners for the matched comparison (PROTOCOL.md).
- `holdout/`: hash-chosen unopened corpus builder (run only after the protocol is frozen).

The v1 solvers and verifiers under `projects/algorithm_solver/literals/` are used unchanged.
