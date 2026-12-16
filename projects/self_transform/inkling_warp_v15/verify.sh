#!/usr/bin/env bash
# Offline receipt replay. No device, model, prompts, external services or labels.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c --quiet ./*.sha256
python3 -B recount.py | cmp - TABLES.md
python3 -B gpu/report.py receipts/gpum01 | cmp - GPU-TABLE.md
python3 -B gpu/twin_report.py receipts/twin01 | cmp - TWIN-TABLE.md
python3 -B words_report.py | cmp - WORDS-TABLE.md
python3 -B quadrant_report.py | cmp - QUADRANT-TABLE.md
python3 -B route_report.py | cmp - ROUTE-TABLE.md
python3 -B paths_report.py | cmp - PATH-TABLE.md
python3 -B payback.py | cmp - PAYBACK-TABLE.md
python3 -B span_report.py | cmp - SPAN-TABLE.md
python3 -B cells_report.py | cmp - CELLS-TABLE.md
python3 -B breadth_report.py | cmp - RANK-TABLE.md
python3 -B exit_check.py
python3 -B arm_report.py | cmp - VISITS-TABLE.md
python3 -B paths_report.py exit01 | cmp - EXIT-TABLE.md
python3 -B paths_report.py exit01 fit01 | cmp - SHORTCUT-TABLE.md
python3 -B state_report.py | cmp - STATES-TABLE.md
python3 -B depth_report.py | cmp - DEPTH-TABLE.md
python3 -B header_check.py | cmp - HEADERS-TABLE.md
python3 -B pulse_report.py | cmp - PULSE-TABLE.md
python3 -B pulse_residual.py | cmp - RESPONSE-TABLE.md
python3 -B gpu/scale_check.py receipts/scalecheck2 | cmp - SCALE-CHECK.txt
python3 -B gpu/scale_report.py receipts/scale01 | cmp - SCALE-TABLE.md
python3 -B gpu/ceiling.py receipts/scale01 | cmp - CEILING-TABLE.md
python3 -B breadth_report.py --score | cmp - BREADTH-A-TABLE.md
python3 -B flex_report.py flex01 | cmp - FLEX-TABLE.md
python3 -B witness_report.py flex01 | cmp - WITNESS-TABLE.md
python3 -B amplitude_report.py | cmp - AMPLITUDE-TABLE.md
python3 -B index_report.py | cmp - INDEX-TABLE.md
python3 -B value_report.py value01 | cmp - VALUE-TABLE.md
python3 -B fit_report.py breadth01 breadth | cmp - BREADTH-TABLE.md
python3 -B seeds.py | cmp - SEEDS-TABLE.md
python3 -B gpu/page_report.py receipts/pageprobe1 receipts/pagetrace1 | sed '$d' | cmp - PAGED-TABLE.md
python3 -B fit_report.py router01 router | cmp - ROUTER-TABLE.md
python3 -B carrier_replay.py carrier01 | cmp - CARRIER-TABLE.md
python3 -B gpu/code_report.py device01 pagetrace1 | cmp - DEVICE-TABLE.md
python3 -B gpu/residency_report.py device01 | cmp - RESIDENCY-TABLE.md
python3 -B gpu/slots_report.py device01 | cmp - SLOTS-TABLE.md
python3 -B gpu/forecast_report.py device01 | cmp - FORECAST-TABLE.md
python3 -B gpu/cut_replay.py splice01 | cmp - CUT-TABLE.md
python3 -B gpu/draft_report.py device01 | cmp - DRAFT-TABLE.md
python3 -B gpu/profile_report.py device01 | cmp - PROFILE-TABLE.md
python3 -B desk_index.py | cmp - DESKS-TABLE.md
python3 -B blend_report.py blend01 | cmp - BLEND-TABLE.md
python3 -B field_report.py | cmp - FIELDS-TABLE.md
python3 -B offset_report.py orders01 blend01 | cmp - ORDERS-TABLE.md
python3 -B half_report.py half01 | cmp - HALF-TABLE.md
python3 -B demo_report.py | cmp - DEMO-TABLE.md
python3 -B bits_report.py bits01 bits02 | cmp - BITS-TABLE.md
python3 -B answer_bits_report.py | cmp - ANSWER-TABLE.md
python3 -B signals_report.py cue cue02 | cmp - CUE-TABLE.md
python3 -B signals_report.py register register01 | cmp - REGISTER-TABLE.md
python3 -B directions_report.py cue02 | cmp - DIRECTIONS-TABLE.md
python3 -B gpu/memo_report.py device01 | cmp - MEMO-TABLE.md
python3 -B gpu/allowance_report.py device01 | cmp - ALLOWANCE-TABLE.md
python3 -B desk_report.py desk01 | cmp - CATALOG-TABLE.md
python3 -B desk_pairs.py desk01 | cmp - PAIRS-TABLE.md
python3 -B desk_full.py desk01 | cmp - CATALOG-EXTENDED-TABLE.md
python3 -B desk_parts_report.py desk01 | cmp - ARGUMENTS-TABLE.md
python3 -B gpu/warm_report.py warm3check | cmp - WARM-CHECK.md
python3 -B gpu/warm_report.py warm01 | cmp - WARM-TABLE.md
python3 -B gpu/choice.py warm01 | cmp - CHOICE-TABLE.md
python3 -B gpu/session_cost.py warm01 | cmp - SESSION-COST-TABLE.md
python3 -B gpu/narrow_report.py narrowcheck warm01 | cmp - NARROW-CHECK.md
python3 -B gpu/narrow_report.py narrow01 warm01 | cmp - NARROW-TABLE.md
python3 -B exchange_report.py exchange01 | cmp - EXCHANGE-TABLE.md
python3 -B carry_report.py carry01 | cmp - CARRY-TABLE.md
python3 -B circuit_report.py - - | cmp - CIRCUITS-TABLE.md
python3 -B bank_report.py bank01 | cmp - BANK-TABLE.md
python3 -B resident_report.py resident01 | cmp - RESIDENT-TABLE.md
python3 -B onset_report.py onset01 | cmp - ONSET-TABLE.md
python3 -B onset_braces.py | cmp - BRACES-TABLE.md
python3 -B transfer_report.py transfer01 | cmp - TRANSFER-TABLE.md
python3 -B gpu/partition_report.py partcheck | cmp - PARTITION-CHECK.md
python3 -B gpu/partition_report.py part01 | cmp - PARTITION-TABLE.md
python3 -B gpu/envelope.py part01 | cmp - HORIZON-TABLE.md
python3 -B gpu/paired_partition.py part01 | cmp - PARTITION-PAIRS.md
python3 -B pieces_report.py | cmp - PIECES-TABLE.md
python3 -B ranges_report.py | cmp - RANGES-TABLE.md
python3 -B taps_report.py | cmp - TAPS-TABLE.md
python3 -B triple_report.py triple01 | cmp - TRIPLES-TABLE.md
python3 -B turn_report.py turn01 - | cmp - TURN-TABLE.md
python3 -B read_report.py read01 | cmp - READ-TABLE.md
python3 -B read_folds_report.py | cmp - READ-FOLDS-TABLE.md
python3 -B reply_report.py reply01 | cmp - REPLY-TABLE.md
python3 -B lex_report.py lex01 | cmp - LEX-TABLE.md
python3 -B assistant_controls.py | cmp - CONTROLS-TABLE.md
python3 -B tape_report.py tape02 | cmp - TAPE-TABLE.md
python3 -B scope_report.py | cmp - SCOPE-TRANSFER-TABLE.md
python3 -B failures_report.py | cmp - FAILURES-TABLE.md
python3 -B calls_report.py calls01 | cmp - CALLS-TABLE.md
python3 -B calls_parts.py calls01 | cmp - CALLS-PARTS.md
python3 -B repeat_report.py tape02 repeat01 | cmp - REPEAT-TABLE.md
python3 -B choice_report.py choice01 | cmp - CALL-FIT-TABLE.md
python3 -B earliest_table.py earliest.json | cmp - EARLIEST-TABLE.md
python3 -B delimit_report.py | cmp - DELIMIT-TABLE.md
python3 -B trials_report.py usual01 | cmp - USUAL-TABLE.md
python3 -B earliest_table.py usual.first.json | cmp - USUAL-FIRST.md
python3 -B eligibility_table.py usual01 | cmp - USUAL-PATHS.md
python3 -B agreement.py | cmp - AGREEMENT-TABLE.md
python3 -B grep_report.py greptrain02 | cmp - GREP-TABLE.md
python3 -B grep_retry_report.py | cmp - GREP-REPLAY.md
python3 -B gpu/chat_report.py partchatcheck greptrain02 | cmp - CHAT-SMALL-TABLE.md
python3 -B gpu/chat_report.py partchat01 greptrain02 | cmp - CHAT-TABLE.md
python3 -B gpu/chat_pairs.py partchat01 greptrain02 | cmp - CHAT-PAIRS.md
python3 -B gpu/literal_report.py | cmp - LITERAL-TABLE.md
python3 -B lookup.py | cmp - LOOKUP-TABLE.md
python3 -B outlines_report.py | cmp - OUTLINES-TABLE.md
python3 -B trials_report.py terminal01 | cmp - TERMINAL-TABLE.md
python3 -B earliest_table.py both.first.json | cmp - TERMINAL-FIRST.md
python3 -B levels.py | cmp - RUNG.md
python3 -B repair_replay.py | cmp - BOOK-RESULT.md
python3 -B group_report.py group01 | cmp - GROUP-TABLE.md
python3 -B forks_report.py forks02 | cmp - FORKS-TABLE.md
python3 -B shear_report.py shear01 | cmp - SHEAR-TABLE.md
python3 -B pot_report.py potential01 | cmp - POTENTIAL-TABLE.md
python3 -B by_domain.py potential01 | cmp - BY-DOMAIN-TABLE.md
python3 -B mix_scores.py potential01 | cmp - MIX-TABLE.md
python3 -B splice_score.py potential01 | cmp - SPLICE-TABLE.md
python3 -B pointer_report.py stages01 | cmp - STAGES-TABLE.md
python3 -B pointer_delta.py stages01 | cmp - STAGES-DELTA.md
printf '%s\n' 'ST15 receipt tables match.'
