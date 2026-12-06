# Results: Multi-Domain Literature & Non-Code Evaluation (`sixbit-multidomain-v1`)

**Frozen preregistration:** [PREREGISTRATION-MULTIDOMAIN-V1.md](PREREGISTRATION-MULTIDOMAIN-V1.md) (`gamma@50bef41fb868e5f7c2c254c7bfce09b86ca2f4c3`, pinned manifests in [SHA256SUMS-MULTIDOMAIN](SHA256SUMS-MULTIDOMAIN)).
**Soundness:** **`0` contradictions**, **`100%` independent replay pass** (`replay_ok: true` across every certified `SAT`/`UNSAT` answer on `suby`), and **`100%` byte-for-byte archive decode verification** across every delivery cell.

---

## 1. Directory & Book-Scale Block-Rank Saturation Map

Measured via frozen `sixbit-peel-v1/peel_solver.py` (`forced_blocks_w2`, `compute_rank_kernel`) in [saturation-map.json](saturation-map.json):

| Domain / Sub-Corpus | Files | Total Bytes | Alphabet `|Sigma|` | Block Rank `r` | Nullity `d = |Sigma| - r` | Forced Blocks | Status | Elapsed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| `literature_english` (Shakespeare + Austen + Melville) | `499` | `9,190,733` | `119` | `117` | `2` | `865` | `d = 2` | `8.12 s` |
| `literature_fr_de` (Candide + Metamorphosis + Faust) | `67` | `538,703` | `113` | `113` | `0` | `663` | Saturated (`d = 0`) | `0.92 s` |
| `literature_all` (Combined Project Gutenberg UTF-8) | `566` | `9,729,436` | `135` | `134` | `1` | `1,093` | `d = 1` | `17.69 s` |
| `wikipedia_xml` (`Special:Export` MediaWiki XML pages) | `36` | `4,401,101` | `566` | `566` | `0` | `3,416` | Saturated (`d = 0`) | `18.58 s` |
| `json_schemas` (SchemaStore public `.json`) | `18` | `1,233,437` | `109` | `108` | `1` | `4,339` | `d = 1` | `2.65 s` |
| `rfc_html` (IETF RFC `.html`) | `14` | `4,141,879` | `126` | `124` | `2` | `3,661` | `d = 2` | `5.53 s` |
| `ietf_rfcs` (IETF RFC `.txt`) | `23` | `4,098,697` | `123` | `121` | `2` | `3,563` | `d = 2` | `4.35 s` |
| `fasta_dna_seq_only` (pure DNA sequence lines) | `9` | `420,593` | `5` | `5` | `0` | `11` | Saturated (`d = 0`) | `0.23 s` |
| `fasta_dna_full` (DNA FASTA with `>` headers) | `9` | `427,174` | `47` | `46` | `1` | `94` | `d = 1` | `0.24 s` |
| `fasta_protein_seq_only` (UniProt amino-acid seqs) | `541` | `220,668` | `23` | `23` | `0` | `551` | Saturated (`d = 0`) | `0.17 s` |
| `fasta_protein_full` (UniProt FASTA with headers) | `541` | `277,783` | `75` | `75` | `0` | `901` | Saturated (`d = 0`) | `0.52 s` |

Pure sequence FASTA (`DNA`, `protein`), `literature_fr_de`, and multi-article `wikipedia_xml` saturate immediately to `d = 0` (`r = |Sigma|`), certifying that singletons are exact without search. Small rank deficits (`d = 1..2`) survive in typographic English literature (`9.19 MB`), schemas, HTML/RFC markup, and DNA FASTA headers.

---

## 2. Experiment 1: Non-Code Exact Capacity, PB Comparison & Cap Toggle (`40` Questions, `16` Groups)

Executed sequentially on `suby` (`taskset -c 0`, `4 GiB` `RLIMIT_AS`, strict `60.0 s` wall, `30.0 s` independent replay) via [run_multidomain_capacity.py](run_multidomain_capacity.py) across `M01..M16` in [instances-multidomain.json](instances-multidomain.json):

| Domain Cohort | Qs | `old_alone` NO / YES | `peel_cascade` NO / YES (`peel_hit`) | `RoundingSat+VeriPB` NO / YES | `cap160` -> `uncapped` `NO`s |
| --- | ---: | ---: | ---: | ---: | ---: |
| `literature_multi` (`M01, M02`) | `5` | `1` / `1` | `1` / `1` (`1`) | `1` / `4` | `1` -> `1` (`M01:93`) |
| `literature_en` (`M03, M04`) | `5` | `0` / `2` | `0` / `2` (`0`) | `0` / `5` | `0` -> `0` |
| `wikipedia_xml` (`M05, M06`) | `6` | `0` / `2` | `0` / `2` (`0`) | `0` / `6` | `0` -> `0` |
| `json_schemas` (`M07, M08`) | `4` | `0` / `0` | `0` / `0` (`0`) | `0` / `0` (`4/4` timeout) | `0` -> `0` |
| `rfc_html` (`M09, M10`) | `4` | `1` / `2` | `1` / `2` (`1`) | `0` / `2` | `1` -> `0` (`M10:83`) |
| `ietf_rfcs` (`M11, M12`) | `5` | `2` / `2` | `2` / `2` (`2`) | `0` / `0` (`5/5` timeout) | `2` -> `0` (`M12:77,78`) |
| `fasta_dna_full` (`M13, M14`) | `6` | `1` / `2` | `1` / `2` (`0`) | `1` / `5` | `1` -> `1` (`M13:38`) |
| `fasta_protein_full` (`M15, M16`) | `5` | `0` / `2` | `0` / `2` (`0`) | `0` / `5` | `0` -> `0` |
| **Total (`40` non-code qs)** | **`40`** | **`5` / `13`** (`193.26 s`) | **`5` / `13` (`4` hits, `191.36 s`)** | **`2` / `27`** (`11` timeouts) | **`5` -> `2`** |

- **Proof-size & PB contrast on `UNSAT`:** `peel_cascade` verified all `5/5` `NO`s (`0.298–0.437 s` for the `4` `peel_hit` proofs, `3.720 s` fallback on `M13:38`; proof files `1,748–2,979 B` on `peel_hit`, `0.181–0.498 s` replay; median paired `NO` speedup `17.68x` over `old_alone`, while overall 40-question wall time stayed essentially flat at `191.36 s` vs. `193.26 s` because `35/40` questions fell back). `RoundingSat+VeriPB 3.0.2` verified `2/5` `NO`s (`M01:93` `13.32 s`, `M13:38` `9.74 s`), timed out at `60 s` on all `3` HTML/RFC `NO`s (`M10:83`, `M12:77`, `M12:78`) plus all `json_schemas` (`4/4`) and `ietf_rfcs` (`5/5`), while finding `27` primal `SAT` witnesses (`vs. 13` for Six-Bit's Lagrangian+hybrid primal, pinning `M01` = `94` and confirming most small non-code groups admit `SAT` dictionaries near `r`).
- **Exact `160`-byte cap toggle (`5 -> 2`):** Removing the cap eliminated `3/5` non-code `NO`s (`rfc_html M10:83` and `ietf_rfcs M12:77,78`), while multilingual `literature_multi` (`M01:93`) and `fasta_dna_full` (`M13:38`) stayed `UNSAT` even uncapped. See [multidomain-capacity-receipt.json](multidomain-capacity-receipt.json) and [multidomain-cap-toggle-receipt.json](multidomain-cap-toggle-receipt.json).

---

## 3. Experiment 2: Cross-Domain Fixed-Slot Delivery vs. BPE & Zstandard

Evaluated via frozen `sixbit-delivery-v1/method.py` + `archive.py` (`100%` byte-for-byte decode verified on every archive) in [multidomain-delivery-receipt.json](multidomain-delivery-receipt.json):

| Domain (Train -> Unseen Bytes) | Cap | Frozen `bpe_exact` (Units) | Frozen `ordinary_tokens` (Units) | Frozen `sixbit_tokens` (Units) | Adapted `ordinary_tokens` (Units) | Frozen `ordinary_bytes` (SBX1 B) | `zstd -3` / `zstd -19` (B) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `literature` (`542,258` -> `884,193` B) | `64` | `802,398` | `743,057` | **`738,177`** | `706,706` | `569,047` | `389,050` / `362,225` |
|  | `128` | `659,604` | `633,934` | **`630,367`** | `598,736` | `559,881` |  |
|  | `256` | **`566,317`** | `566,318` | `566,318` | **`566,317`** | `559,881` |  |
| `wikipedia_xml` (`765,329` -> `790,568` B) | `64` | `755,430` | `748,030` | `748,030` | **`740,604`** | `580,079` | `284,183` / `251,656` |
|  | `128` | `622,966` | `607,794` | `607,794` | **`602,894`** | `535,565` |  |
|  | `256` | `538,751` | `538,751` | `538,751` | `538,751` | `535,565` |  |
| `json_html` (`859,579` -> `710,012` B) | `64` | `623,935` | `622,409` | `620,915` | **`596,661`** | `489,582` | `151,368` / `125,716` |
|  | `128` | **`505,765`** | `508,088` | `507,545` | **`489,266`** | `450,856` |  |
|  | `256` | **`431,379`** | `431,382` | `431,382` | **`431,379`** | `432,762` |  |
| `ietf_rfcs` (`817,113` -> `1,328,596` B) | `64` | `1,178,769` | `1,165,798` | `1,165,798` | **`1,121,927`** | `894,225` | `364,636` / `302,753` |
|  | `128` | **`947,596`** | `956,760` | `956,760` | `931,237` (`sixbit`: `930,350`) | `843,007` |  |
|  | `256` | `815,823` | `815,823` | `815,823` | `815,823` | `817,080` |  |
| `fasta` (`124,083` -> `352,898` B) | `64` | `222,263` | `190,249` | `190,249` | **`179,745`** | `144,225` | `123,654` / `105,554` |
|  | `128` | `161,785` | `152,125` | `152,125` | **`148,916`** | `137,899` |  |
|  | `256` | `137,580` | `137,580` | `137,580` | `137,580` | `142,220` |  |

Three sharp empirical generalizations vs. the earlier JavaScript-only panel (`749,870` vs. `722,835` against `bpe_exact` at 64 slots):
1. **Escape-penalty reversals depend on corpus structure, not a universal 64-slot law:** Frozen `ordinary_tokens` *beat* `bpe_exact` at 64 slots across all 5 non-code domains (most strongly on compact-alphabet `fasta`, `190,249` vs. `222,263`, and `literature`, `743,057` vs. `802,398`), while losing slightly to `bpe_exact` at `128` slots on `json_html` (`508,088` vs. `505,765`) and `ietf_rfcs` (`956,760` vs. `947,596`).
2. **`E(0)` rank guidance (`sixbit_tokens`) is no longer identical to `ordinary_tokens` outside JS:** Whereas JS gave `42/42` identical fits, `sixbit_tokens` diverged on `literature` (`-4,880` units frozen vs. `+10,291` adapted at 64 slots; `-3,567` vs. `+6,136` at 128), `json_html` (`-1,494` and `-543` frozen), and `ietf_rfcs` (`-887` adapted at 128).
3. **Adaptation helps tokens, and `zstd` dominates static archive bytes:** Batch adaptation cut tokens in every domain at `64` and `128` slots, yet independently decodable per-file `zstd -19` frames were smaller than every `64/128/256`-slot standalone dictionary archive in all `5/5` non-code domains as well as JavaScript.
