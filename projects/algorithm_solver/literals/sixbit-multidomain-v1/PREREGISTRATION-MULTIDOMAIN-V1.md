# Preregistration: Multi-Domain Literature & Non-Code Evaluation (`sixbit-multidomain-v1`)

Frozen prior to running Experiment 1 (`suby` capacity/cascade/PB/cap-toggle race) or Experiment 2 (`64/128/256`-slot fixed-budget delivery benchmark across all 5 non-code domains).

## 1. Suite Design (Zero Solver Peeking During Selection)

Fetched and SHA-256 pinned in [source-manifest.json](source-manifest.json) via [fetch_multidomain_suite.py](fetch_multidomain_suite.py):

1. **Classic Literature (Project Gutenberg UTF-8):** English (*Complete Works of Shakespeare*, *Pride and Prejudice*, *Sense and Sensibility*, *Emma*, *Moby-Dick*) and French/German (*Candide*, *Die Verwandlung*, *Faust*), `566` chapter/work parts (`9,729,436` bytes total).
2. **Encyclopedic Markup (Wikipedia `Special:Export` XML):** `36` MediaWiki XML article documents (`4,401,101` bytes total across disjoint train vs. unseen article splits).
3. **Structured JSON Schemas & HTML Specs:** `18` real SchemaStore JSON schemas (`1,233,437` bytes) and `14` IETF RFC HTML specifications (`4,141,879` bytes).
4. **Technical Prose Standards (IETF RFC `.txt`):** `23` complete RFC plain-text documents (`4,098,697` bytes total across disjoint RFC splits).
5. **Bioinformatics FASTA (NCBI DNA + UniProt Reviewed Protein Families):** `9` viral/mitochondrial DNA genomes (`427,174` B FASTA; `420,593` B pure sequence) and `541` reviewed protein sequences across 5 families (`277,783` B FASTA; `220,668` B pure sequence).

## 2. Structural Artifacts Measured

1. **Directory / Book-Scale Block-Rank Saturation Map (`saturation-map.json`):** Computed directly via frozen `sixbit-peel-v1/peel_solver.py` (`forced_blocks_w2`, `compute_rank_kernel`), recording honestly where non-code corpora saturate to `d = |Sigma| - r = 0` vs. where non-trivial rank deficits (`d >= 1`) survive.
2. **Experiment 1 (`run_multidomain_capacity.py` on `suby`):** `16` non-saturated (`d >= 2`) small groups (`40` budget questions `{r, r+1, r+2} ∩ [1, |Sigma|-1]`) balanced at `2` groups per eligible non-code cohort in `instances-multidomain.json`, executed sequentially under single-core (`taskset -c 0`), `4 GiB` `RLIMIT_AS`, strict `60.0 s` wall-clock cap, `30.0 s` independent replay:
   - `old_alone` (`capacity-hybrid-certificate-v1/hybrid.py` + `verify_independent.py`)
   - `peel_cascade` (`Peel(2.0 s) -> Old Six-Bit(60 - t_p1)`)
   - `roundingsat_veripb` (`pb_w2_peel_race.py` + `RoundingSat` + `VeriPB 3.0.2`)
   - Exact paired toggle: `peel_cap160` (`W2_cap160`) vs. `peel_uncapped` (`W2_uncapped`) using frozen `peel_solver.py`.
3. **Experiment 2 (`run_multidomain_delivery.py`):** Exact frozen `sixbit-delivery-v1/method.py` + `archive.py` evaluated at `64`, `128`, and `256` total slots across all 5 non-code domains (strictly file/work/family-disjoint train -> unseen held-out splits, both frozen and batch-adapted) against frozen `bpe_exact`, `bpe_native`, and per-file `zstd -3` / `zstd -19`, with 100% byte-for-byte archive decode verification.

## 3. Soundness & Honest Reporting Rules

- **Soundness:** `0` contradictions across any certified `SAT` vs. `UNSAT` verdicts and `100%` `replay_ok == true` / `100%` byte-for-byte archive decode equality.
- **Zero cherry-picking:** Report every domain's saturation (`d = 0` where saturated), cascade total wall time alongside median/p90 timings, PB verdicts, cap-toggle transitions, and all delivery slots honestly.
