# Cooperative-Repair Shuffle Audit (`bits-coop-repair-v1`)

Date: 2026-11-29 (UTC)
Scope: CPU-only forensic audit of `67/180` shuffled passes vs `12/180` silence passes (`$0` GPU spend; Six-Bit solver benchmark untouched).
Audit script & full per-case receipt: [`audit_shuffle.py`](audit_shuffle.py), [`shuffle_audit_receipt.json`](shuffle_audit_receipt.json).

---

## 1. Exact Accounting of `67/180` vs `12/180` (`typed_record_10b`, seed `42`)

A packet moving to a different task index (`src_task_id != task_id`) inside the same `(receiver_context, message_shape)` stratum does **not** prove its meaning changed. In the 180-task benchmark, each of the 12 families contains:
- **`1` singleton stratum (`size == 1`)**: the `b_unaided_solvable` task (unique 2-prerequisite receiver context; cannot be shuffled with any other task); and
- **`1` non-singleton stratum (`size == 14`)**: `5` parameterized instances of Bug 0, `5` of Bug 1, and `4` of Bug 2 sharing identical receiver context and message shape, where all instances of the same bug encode to the **exact same 10-bit wire payload**.

Under a random index derangement of those `12` strata of size `14` (`seed = 42`, `0` context mismatches, `0` shape mismatches), the `67/180` passes decompose exhaustively as follows:

| Group / Outcome Bucket | Cases | Passed | Failed | Explanation |
| --- | ---: | ---: | ---: | --- |
| **Singleton strata (`size == 1`, NOT shuffled)** | **12** | **12** | **0** | All `12` `b_unaided_solvable` items; identical to `b_unaided_silence` (`12/180`). |
| **Non-singleton shuffled (`size == 14` x `12` strata)** | **168** | **55** | **113** | All `168/168` packets moved to a different task index (`dst != src`). |
| &nbsp;&nbsp;↳ `wire_bytes` & decoded facts **UNCHANGED** | 57 | **54** | 3 | Packet moved to another parameterized instance of the **same bug** (`57/168 = 33.9%`); meaning did NOT change. (The 3 fails are pre-existing blind CPU reference misses.) |
| &nbsp;&nbsp;↳ Decoded facts **GENUINELY CHANGED** | 111 | **1** | 110 | `0/111` still fit the receiving task's `true_facts`; `0/111` passed via a different patch; `110/111` picked a wrong patch and failed executable tests; **`1/111` (`0.90%`)** picked the receiving case's canonical patch via an exact score tie. |
| **Total** | **180** | **67** | **113** | **`67 = 12 (singletons) + 54 (same-meaning collisions) + 1 (tie-break) + 0 (non-canonical passes)`** |

### Exact Breakdown of the Single Changed-Facts Pass (`1/111`)

- **Case:** `holdout_wrap_break_03` (`text_wrap`, canonical patch: `hard_break_long_words`) received the shuffled packet from `holdout_wrap_softzero_03` (`EMPTY_OR_NONE_GUARD / ZERO_OR_EMPTY / WRONG_VALUE / EMPTY_INPUT`).
- **Did decoded facts change?** Yes (all 4 fields changed).
- **Did those facts still fit `holdout_wrap_break_03`'s `true_facts`?** No (`OVERFLOW_OR_CAP / ABOVE_CAP / INVARIANT_BROKEN / HIGH_EDGE`).
- **Did the receiver pick a different patch that passed?** **No (`0/111`).** Because every task has a unique canonical executable target, no non-canonical patch ever passed. Instead, in the blind CPU reference receiver (`eval_harness.blind_select_patch_from_facts`), both `hard_break_long_words` (which also raises `ValueError` on `width <= 0`) and `empty_on_nonpositive_width` tied at `score = 7.5` on `EMPTY_OR_NONE_GUARD + EMPTY_INPUT`, and `hard_break_long_words` appeared earlier in the task's permuted `P0..P3` candidate list.

---

## 2. Strict Payload-Changed Matched Shuffle (`src_wire_bytes != dst_wire_bytes`)

Because each 14-item stratum has class sizes `(5, 5, 4)` with `max_class = 5 <= 14 // 2 = 7`, a cyclic shift over payload-grouped items inside each identical `(receiver_context, message_shape)` stratum guarantees **`src_wire_bytes != dst_wire_bytes` on `168/168` non-singleton tasks** while preserving `0` context mismatches and `0` shape mismatches.

This mode is now built directly into `verifier.shuffle_packets_matched_context_shape(..., require_payload_change=True)` and `eval_harness.ProtocolArm(..., shuffle_require_payload_change=True)` so every future GPU run reports both raw index-deranged and payload-changed matched shuffles with singleton strata separated:

| Channel Arm | Unshuffled Total | Silence Baseline | Payload-Changed Total | Singletons (`size=1`) | Non-Singletons (`size=14`) | Facts Changed (`Non-Sing`) | Changed-Facts Canonical Pass | Different Patch Passed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `typed_fact_set_20b` | `178/180` | `12/180` | **`12/180`** | `12/12` | **`0/168` (`0.0%`)** | `168/168` | `0` | **`0`** |
| `typed_record_10b` | `175/180` | `12/180` | **`14/180`** | `12/12` | **`2/168` (`1.2%`)** | `168/168` | `2` | **`0`** |
| `fixed_5x16_20b` | `175/180` | `12/180` | **`14/180`** | `12/12` | **`2/168` (`1.2%`)** | `168/168` | `2` | **`0`** |
| `fixed_4x32_20b` | `175/180` | `12/180` | **`14/180`** | `12/12` | **`2/168` (`1.2%`)** | `168/168` | `2` | **`0`** |
| `concise_text_24b` | `169/180` | `12/180` | **`16/180`** | `12/12` | **`4/168` (`2.4%`)** | `168/168` | `4` | **`0`** |

**Conclusion:** The `67/180` pass count under the earlier index derangement was **not** a receiver-side leak or non-unique patch bug — `54` of the `55` non-singleton passes were same-bug payload collisions where the packet bytes and decoded facts did not change at all, `0` non-canonical patches passed, and enforcing `src_wire_bytes != dst_wire_bytes` drops non-singleton accuracy from `97–99%` down to `0.0%–2.4%` (`12–16/180` total, matching `12/180` silence).
