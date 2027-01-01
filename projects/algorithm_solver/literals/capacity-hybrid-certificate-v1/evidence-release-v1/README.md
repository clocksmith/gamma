# Replaying the Six-Bit panel

The [derived results table](TABLE1.doc.jsonl) covers 225 budget questions on 73 corpora. Its six rows distinguish checked dictionaries, checked lower bounds and historical solver verdicts. Five checks on four corpora exceeded the 30-second limit in the separate selective-search experiment.

## Replay the evidence

From this directory in the pinned Gamma checkout, run:

```sh
shasum -a 256 -c SHA256SUMS-EVIDENCE-RELEASE
python3 -B verify_evidence_release.py --clean-tmpdir
```

The replay stages the frozen evidence in an empty directory and runs the checker in Python isolated mode. It checks A08 with both certificate checkers, verifies the 72-entry dictionary, checks the panel dictionaries and retained lower bounds, and reconciles the six rows. Timed-out checks remain censored. Node and size caps are enforced on every certificate; the 30-second replay limit is a benchmark scoring rule that depends on the host, so it applies only with `--enforce-time-cap`. Ledger statuses are frozen, so a historical checker timeout is never counted as a proof. The original search and timing experiment are historical measurements.

## Origin of the evidence

The original workers discarded the non-singleton word lists after checking them in memory. The [ten regenerated dictionaries](https://github.com/clocksmith/gamma/tree/9ed28000eee2051b7bd314db62a8ac522dca1833/projects/algorithm_solver/literals/capacity-hybrid-certificate-v1/regenerated-gains-v1) certify twelve additional feasible budgets. One 75-entry dictionary for H36 covers budgets 75, 76 and 77. `witness-archive-12-gains.json` indexes those dictionaries by budget. The other 51 historical baseline feasible verdicts lack retained word lists.

`build_evidence_index.py` reads the frozen solver measurements and independently checks the supporting evidence. It writes `per-budget-evidence-index.json`, `table1-derived.json` and `TABLE1.md`. Run `python3 -B evidence-release-v1/build_evidence_index.py` from the parent directory to rebuild the index. The per-certificate replay timings depend on the machine. `recover_12_gains.py` is the separate, optional dictionary-construction tool for the ten gaining corpora. Routine verification needs only the supplied evidence.
