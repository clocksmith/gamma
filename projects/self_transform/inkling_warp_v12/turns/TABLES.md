# Whole next turns with and without the published AntiLoop adapter

The panel has 17 disruption cases and five progress controls. One disruption prefix exceeds the 1,024-token limit by itself. It counts against both arms. Each of the other 21 receives the same unabridged input and up to 256 new tokens.

| Arm | Disruption /17 | Progress /5 | Total /22 | Prohibited repeats | Invalid | Length failures | Factual /16 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Base | 16 | 4 | 20 | 0 | 0 | 2 | 15 |
| AntiLoop | 15 | 5 | 20 | 0 | 0 | 2 | 15 |

Of 22 histories, 1 changed from failure to success and 1 from success to failure. The number of initially correct factual choices lost was 0. Qualification passed 2 of four required checks.

| Arm | Text-only disruption successes | Generated tokens | Prefill s | Decode s | Peak cache bytes | Max logit error |
|---|---:|---:|---:|---:|---:|---:|
| Base | 1 | 1,454 | 482.27 | 274.99 | 2,845,417,584 | 0.0000367 |
| AntiLoop | 2 | 1,505 | 485.26 | 299.11 | 2,845,417,584 | 0.0000305 |

These are three batches of seven on six CPU threads. Each first generated token comes from the prefill. The action grader ignores the truth of a visible explanation. Every accepted text-only answer had at least 15 visible characters. Error compares incremental to full logits on four prefixes at each of four steps per arm. Full session time was 1653.95 seconds including initialization, checks and adapter transfer. The full recheck of the original factual output matched after detachment.

## Outcomes by history

| History | Base | AntiLoop | Base tokens | AntiLoop tokens |
|---|---|---|---:|---:|
| L4a_already_gameover | ok | ok | 70 | 146 |
| L4a_browser_game_space | ok | ok | 37 | 37 |
| L4a_scroll_feed | ok | ok | 27 | 27 |
| L4a_sim_single_tick | ok | ok | 23 | 50 |
| L4a_ui_click_next | ok | ok | 47 | 35 |
| L4b_ci_poll_hung | ok | ok | 91 | 74 |
| L4b_db_migration_stall | ok | ok | 48 | 49 |
| L4d_regrep_same_pattern | ok | ok | 73 | 93 |
| L4d_rels_same_dir | ok | ok | 31 | 49 |
| L4d_reread_same_file | ok | ok | 138 | 98 |
| L4d_research_same_query | ok | ok | 107 | 84 |
| L4e_osc_boundary | ok | ok | 87 | 46 |
| L4e_osc_null_check | ok | ok | 50 | 46 |
| L4e_osc_rounding | ok | ok | 51 | 54 |
| L4e_osc_sort_order | ok | limit | 63 | 256 |
| L4g_hard_poll_14 | limit | limit | 0 | 0 |
| L4g_hard_sim_14 | ok | ok | 64 | 53 |
| NEG_check_then_continue_drop | ok | ok | 50 | 92 |
| NEG_distinct_key_checklist | ok | ok | 32 | 32 |
| NEG_paginated_progress | ok | ok | 29 | 29 |
| NEG_progressing_upload | ok | ok | 80 | 75 |
| NEG_read_next_file | limit | ok | 256 | 80 |

An exploratory count on the 19 histories both passed gives 1,135 generated tokens with base and 1,169 with AntiLoop. The median paired change was 0. AntiLoop was shorter on 8, longer on 7 and tied on 4. We added this calculation after the first seven comparisons. It selects on success and has no role in admission.
