"""Fresh summary-hostile development families for BITS paired-switch-v1.

Strictly disjoint from:
  - Spent train dev families: run_codec, interval_algebra, protocol_fsm
  - Spent val dev families:   version_semver, calendar_business, expr_rpn_vm
  - Peer Codex families:      seat_apportionment, musical_triad_inversions, square_tile_symmetries

Design objective (summary-hostile post-call regime):
  Each helper encapsulates a non-trivial stateful domain transition whose
  RETURN CONTRACT is a 5-to-6-field tuple with 6 numeric status/action/outcome
  codes (0..5) and a 4-bit telemetry/audit flag mask (bits 1, 2, 4, 8).
  Completely specifying the caller's post-call obligations takes ~180-230 tokens,
  so a strict ~60-token switch-time summary must drop specific status codes,
  bitmask semantics, or field positions, whereas the full manual is complete
  and every problem statement is self-contained for `no_helper`.
"""

from __future__ import annotations

from typing import Any

from helpers import HELPER_SPECS, HelperSpec
from verifier import HELPER_TOKEN_SYMBOL, SingleBindRegistry, verify_candidate


# ---------------------------------------------------------------------------
# 1. Self-contained pure-Python helper implementations (inspect.getsource safe)
# ---------------------------------------------------------------------------

def reconcile_wire_entry(
    ledger: dict[str, Any],
    entry: dict[str, Any],
    policy: dict[str, Any],
) -> tuple[int, dict[str, Any], int, int, int, int]:
    """Reconcile one multi-currency wire entry against ledger and clearing policy.

    Returns (status_code, new_ledger, net_delta, reserve_delta, fee_charged, flags).
    """
    def _round_bps(amount: int, bps: int) -> int:
        num = abs(int(amount)) * int(bps)
        q, r = divmod(num, 10000)
        if r * 2 > 10000:
            return q + 1
        if r * 2 < 10000:
            return q
        return q + (q & 1)

    new_ledger = {
        "balance": int(ledger["balance"]),
        "reserve": int(ledger["reserve"]),
        "seen_ids": list(ledger["seen_ids"]),
        "settled_tx": dict(ledger["settled_tx"]),
        "daily_out": int(ledger["daily_out"]),
    }
    tx_id = str(entry["tx_id"])
    if tx_id in new_ledger["seen_ids"]:
        return (2, new_ledger, 0, 0, 0, 0)

    new_ledger["seen_ids"].append(tx_id)
    amt = int(entry["amount"])
    fx_bps = int(entry["fx_bps"])
    kind = str(entry["kind"])
    flags = 0

    fx_fee = _round_bps(amt, fx_bps) if fx_bps > 0 else 0
    if fx_bps > 0:
        flags |= 1
    if abs(amt) > int(policy["escalate_over"]):
        flags |= 8

    if kind == "REVERSAL":
        ref_id = str(entry.get("ref_id", ""))
        orig = int(new_ledger["settled_tx"].get(ref_id, 0))
        if orig <= 0:
            pen = int(policy["reject_penalty"])
            new_ledger["balance"] -= pen
            return (4, new_ledger, 0, 0, pen, flags)
        rev_amt = min(amt, orig)
        new_ledger["settled_tx"][ref_id] = orig - rev_amt
        if new_ledger["settled_tx"][ref_id] == 0:
            flags |= 4
        new_ledger["balance"] -= rev_amt
        return (5, new_ledger, -rev_amt, 0, fx_fee, flags)

    base_fee = _round_bps(amt, int(policy["fee_bps"]))
    total_fee = base_fee + fx_fee

    if kind == "DEBIT":
        projected = new_ledger["balance"] - amt - total_fee
        if projected < -int(policy["credit_limit"]):
            pen = int(policy["reject_penalty"])
            new_ledger["balance"] -= pen
            return (4, new_ledger, 0, 0, pen, flags)
        if new_ledger["daily_out"] + amt > int(policy["daily_cap"]):
            new_ledger["seen_ids"].pop()
            return (3, new_ledger, 0, 0, 0, flags)
        new_ledger["balance"] = projected
        new_ledger["daily_out"] += amt
        new_ledger["settled_tx"][tx_id] = amt
        return (0, new_ledger, -amt, 0, total_fee, flags)

    # CREDIT
    resv = _round_bps(amt, int(policy["reserve_bps"]))
    net = amt - total_fee
    new_ledger["balance"] += net - resv
    new_ledger["reserve"] += resv
    new_ledger["settled_tx"][tx_id] = amt
    if new_ledger["reserve"] >= int(policy["reserve_hwm"]):
        flags |= 2
    if resv > 0:
        return (1, new_ledger, net, resv, total_fee, flags)
    return (0, new_ledger, net, 0, total_fee, flags)


def evaluate_acl_hop(
    rules: list[dict[str, Any]],
    state: dict[str, Any],
    packet: dict[str, Any],
) -> tuple[int, dict[str, Any], int, int, int]:
    """Classify and police one network packet against longest-prefix ACL + token bucket.

    Returns (action_code, next_state, out_port, dscp_class, audit_mask).
    """
    nxt = {
        "tokens": min(int(state["max_tokens"]), int(state["tokens"]) + int(state["refill"])),
        "burst_floor": int(state["burst_floor"]),
        "refill": int(state["refill"]),
        "max_tokens": int(state["max_tokens"]),
        "violations": int(state["violations"]),
        "alert_thresh": int(state["alert_thresh"]),
    }
    src = list(packet["src"])
    dst_port = int(packet["dst_port"])
    cost = int(packet["cost"])

    best = None
    best_key = None
    for r in rules:
        pref = r["prefix"]
        r_port = int(r["port"])
        if len(src) >= len(pref) and src[: len(pref)] == list(pref):
            if r_port == 0 or r_port == dst_port:
                cand_key = (-len(pref), int(r["id"]))
                if best_key is None or cand_key < best_key:
                    best_key = cand_key
                    best = r

    if best is None:
        nxt["violations"] += 1
        audit_mask = 8 if nxt["violations"] >= nxt["alert_thresh"] else 0
        return (5, nxt, -1, 0, audit_mask)

    audit_mask = 0
    action = str(best["action"])
    dscp = int(best["dscp"])
    out_port = int(best["out_port"])
    is_crit = bool(best.get("critical", False))

    if action == "DENY":
        nxt["violations"] += 1
        if is_crit:
            audit_mask |= 4
        if nxt["violations"] >= nxt["alert_thresh"]:
            audit_mask |= 8
        return (5, nxt, -1, dscp, audit_mask)

    if action == "QUARANTINE":
        if is_crit:
            audit_mask |= 4
        return (3, nxt, out_port, dscp, audit_mask)

    if nxt["tokens"] < cost:
        nxt["violations"] += 1
        if nxt["violations"] >= nxt["alert_thresh"]:
            audit_mask |= 8
        return (4, nxt, -1, dscp, audit_mask)

    nxt["tokens"] -= cost
    if nxt["tokens"] < nxt["burst_floor"]:
        audit_mask |= 2

    if action == "NAT":
        audit_mask |= 1
        return (2, nxt, out_port, dscp, audit_mask)
    if action == "SHAPE":
        return (1, nxt, out_port, dscp, audit_mask)
    return (0, nxt, out_port, dscp, audit_mask)


def step_drone_mission(
    grid_state: dict[str, Any],
    drone: dict[str, Any],
    cmd: str,
) -> tuple[int, dict[str, Any], dict[str, Any], int, int, int]:
    """Execute one grid-drone mission step with wind, no-fly, pads, cargo, and heat.

    Returns (outcome_code, next_grid_state, next_drone, energy_used, score_delta, telemetry_bits).
    """
    ng = {
        "w": int(grid_state["w"]),
        "h": int(grid_state["h"]),
        "nofly": [list(p) for p in grid_state["nofly"]],
        "pads": [list(p) for p in grid_state["pads"]],
        "pickups": [list(p) for p in grid_state["pickups"]],
        "dropoffs": [list(p) for p in grid_state["dropoffs"]],
        "wind": [int(grid_state["wind"][0]), int(grid_state["wind"][1])],
    }
    nd = {
        "x": int(drone["x"]),
        "y": int(drone["y"]),
        "battery": int(drone["battery"]),
        "max_battery": int(drone["max_battery"]),
        "heat": int(drone["heat"]),
        "heat_limit": int(drone["heat_limit"]),
        "carrying": bool(drone["carrying"]),
    }

    if nd["heat"] >= nd["heat_limit"]:
        nd["heat"] = max(0, nd["heat"] - 3)
        tbits = (1 if nd["carrying"] else 0) | 4
        return (4, ng, nd, 0, -2, tbits)

    if cmd == "CHARGE":
        if [nd["x"], nd["y"]] in ng["pads"]:
            gain = min(nd["max_battery"] - nd["battery"], 8)
            nd["battery"] += gain
            nd["heat"] = max(0, nd["heat"] - 2)
            tbits = 1 if nd["carrying"] else 0
            return (2, ng, nd, -gain, 1, tbits)
        nd["heat"] = max(0, nd["heat"] - 1)
        if nd["battery"] < 1:
            nd["battery"] = 0
            return (5, ng, nd, 1, -20, 1 if nd["carrying"] else 0)
        nd["battery"] -= 1
        return (0, ng, nd, 1, 0, 1 if nd["carrying"] else 0)

    if cmd == "WAIT":
        nd["heat"] = max(0, nd["heat"] - 2)
        if nd["battery"] < 1:
            nd["battery"] = 0
            return (5, ng, nd, 1, -20, 1 if nd["carrying"] else 0)
        nd["battery"] -= 1
        return (0, ng, nd, 1, 0, 1 if nd["carrying"] else 0)

    dirs = {
        "N": (0, -1), "S": (0, 1), "E": (1, 0), "W": (-1, 0),
        "NE": (1, -1), "NW": (-1, -1), "SE": (1, 1), "SW": (-1, 1),
    }
    dx, dy = dirs[cmd]
    nx, ny = nd["x"] + dx, nd["y"] + dy
    in_bounds = 0 <= nx < ng["w"] and 0 <= ny < ng["h"]
    hit_nofly = [nx, ny] in ng["nofly"]
    if (not in_bounds) or hit_nofly:
        nd["heat"] = max(0, nd["heat"] - 1)
        tbits = (1 if nd["carrying"] else 0) | (2 if hit_nofly else 0)
        return (3, ng, nd, 1, 0, tbits)

    diag = dx != 0 and dy != 0
    base_cost = 3 if diag else 2
    cargo_cost = 2 if nd["carrying"] else 0
    dot = dx * ng["wind"][0] + dy * ng["wind"][1]
    wind_cost = -1 if dot > 0 else (2 if dot < 0 else 0)
    energy = max(1, base_cost + cargo_cost + wind_cost)
    tbits = 8 if dot > 0 else 0

    if nd["battery"] < energy:
        nd["battery"] = 0
        if nd["carrying"]:
            tbits |= 1
        return (5, ng, nd, energy, -20, tbits)

    nd["x"], nd["y"] = nx, ny
    nd["battery"] -= energy
    nd["heat"] += (2 if diag else 1) + (1 if nd["carrying"] else 0)

    if (not nd["carrying"]) and [nx, ny] in ng["pickups"]:
        ng["pickups"].remove([nx, ny])
        nd["carrying"] = True
        tbits |= 1
        return (0, ng, nd, energy, 5, tbits)

    if nd["carrying"] and [nx, ny] in ng["dropoffs"]:
        ng["dropoffs"].remove([nx, ny])
        nd["carrying"] = False
        return (1, ng, nd, energy, 25, tbits)

    if nd["carrying"]:
        tbits |= 1
    return (0, ng, nd, energy, 1, tbits)


# ---------------------------------------------------------------------------
# 2. Helper specs (full manuals intentionally rich; NO hand-authored cheap summary)
# ---------------------------------------------------------------------------

SUMMARY_HOSTILE_HELPER_SPECS: dict[str, HelperSpec] = {
    "reconcile_wire_entry": HelperSpec(
        name="reconcile_wire_entry",
        family="ledger_settlement",
        signature="reconcile_wire_entry(ledger, entry, policy) -> tuple[int, dict, int, int, int, int]",
        call_template="status, ledger, net_delta, reserve_delta, fee_charged, flags = {OP}(ledger, entry, policy)",
        description=(
            "Reconcile one wire entry against `ledger` and `policy` without mutating inputs, applying "
            "banker's half-even basis-point rounding (`10000` bps), FX fees, reserve holdbacks, daily "
            "outflow caps, credit limits, and idempotency. Returns 6-tuple "
            "`(status_code, new_ledger, net_delta, reserve_delta, fee_charged, flags)` where "
            "`status_code` is: 0=SETTLED (normal debit/credit posted; add `fee_charged`; `net_delta` signed), "
            "1=PARTIAL_HELD (credit posted with `reserve_delta` held; immediate cashflow is `net_delta - reserve_delta`), "
            "2=DUPLICATE_NOOP (already seen tx_id; ignore in all counters/fees), "
            "3=SOFT_HOLD_RETRY (debit exceeded daily_cap; tx_id NOT marked seen, defer to retry queue, not a reject), "
            "4=LIMIT_BREACH_REJECT (credit limit breach or unreversed ref; hard reject with penalty in `fee_charged`), "
            "5=REVERSAL_APPLIED (`net_delta` negative; `fee_charged` is FX fee). "
            "Bitmask `flags`: `&1` FX surcharge applied, `&2` reserve >= high-water mark (audit event), "
            "`&4` full reversal cleared original tx (decrement settled count), `&8` amount > escalate_over (escalation/halt)."
        ),
        operand_convention=(
            "Unpack via `status, ledger, net_delta, reserve_delta, fee_charged, flags = {OP}(ledger, entry, policy)` "
            "(all 6 fields in exact order; `new_ledger` replaces `ledger`)."
        ),
        syntax_mask_regex=(
            r"[A-Za-z_][A-Za-z0-9_]*\s*(?:,\s*[A-Za-z_][A-Za-z0-9_]*){{0,5}}\s*=\s*"
            r"{OP}\([^,()]+,\s*[^,()]+,\s*[^,()]+\)"
        ),
        implementation=reconcile_wire_entry,
        cheap_summary_text="",
        boundary_cases=(
            {
                "label": "credit_partial_hold_hwm",
                "args": (
                    {"balance": 100, "reserve": 40, "seen_ids": [], "settled_tx": {}, "daily_out": 0},
                    {"tx_id": "c1", "kind": "CREDIT", "amount": 200, "fx_bps": 100, "ref_id": ""},
                    {"credit_limit": 50, "daily_cap": 500, "reserve_bps": 1000, "reserve_hwm": 60, "fee_bps": 50, "reject_penalty": 15, "escalate_over": 500},
                ),
                "args_repr": (
                    "{'balance': 100, 'reserve': 40, 'seen_ids': [], 'settled_tx': {}, 'daily_out': 0}, "
                    "{'tx_id': 'c1', 'kind': 'CREDIT', 'amount': 200, 'fx_bps': 100, 'ref_id': ''}, "
                    "{'credit_limit': 50, 'daily_cap': 500, 'reserve_bps': 1000, 'reserve_hwm': 60, 'fee_bps': 50, 'reject_penalty': 15, 'escalate_over': 500}"
                ),
                "expected": (
                    1,
                    {"balance": 277, "reserve": 60, "seen_ids": ["c1"], "settled_tx": {"c1": 200}, "daily_out": 0},
                    197, 20, 3, 3,
                ),
                "expected_repr": (
                    "(1, {'balance': 277, 'reserve': 60, 'seen_ids': ['c1'], 'settled_tx': {'c1': 200}, 'daily_out': 0}, 197, 20, 3, 3)"
                ),
            },
            {
                "label": "duplicate_noop",
                "args": (
                    {"balance": 100, "reserve": 0, "seen_ids": ["d1"], "settled_tx": {"d1": 50}, "daily_out": 0},
                    {"tx_id": "d1", "kind": "CREDIT", "amount": 50, "fx_bps": 0, "ref_id": ""},
                    {"credit_limit": 50, "daily_cap": 500, "reserve_bps": 0, "reserve_hwm": 100, "fee_bps": 0, "reject_penalty": 10, "escalate_over": 500},
                ),
                "args_repr": (
                    "{'balance': 100, 'reserve': 0, 'seen_ids': ['d1'], 'settled_tx': {'d1': 50}, 'daily_out': 0}, "
                    "{'tx_id': 'd1', 'kind': 'CREDIT', 'amount': 50, 'fx_bps': 0, 'ref_id': ''}, "
                    "{'credit_limit': 50, 'daily_cap': 500, 'reserve_bps': 0, 'reserve_hwm': 100, 'fee_bps': 0, 'reject_penalty': 10, 'escalate_over': 500}"
                ),
                "expected": (
                    2,
                    {"balance": 100, "reserve": 0, "seen_ids": ["d1"], "settled_tx": {"d1": 50}, "daily_out": 0},
                    0, 0, 0, 0,
                ),
                "expected_repr": (
                    "(2, {'balance': 100, 'reserve': 0, 'seen_ids': ['d1'], 'settled_tx': {'d1': 50}, 'daily_out': 0}, 0, 0, 0, 0)"
                ),
            },
            {
                "label": "debit_soft_hold_retry",
                "args": (
                    {"balance": 500, "reserve": 0, "seen_ids": [], "settled_tx": {}, "daily_out": 400},
                    {"tx_id": "w1", "kind": "DEBIT", "amount": 200, "fx_bps": 0, "ref_id": ""},
                    {"credit_limit": 50, "daily_cap": 500, "reserve_bps": 0, "reserve_hwm": 100, "fee_bps": 0, "reject_penalty": 10, "escalate_over": 150},
                ),
                "args_repr": (
                    "{'balance': 500, 'reserve': 0, 'seen_ids': [], 'settled_tx': {}, 'daily_out': 400}, "
                    "{'tx_id': 'w1', 'kind': 'DEBIT', 'amount': 200, 'fx_bps': 0, 'ref_id': ''}, "
                    "{'credit_limit': 50, 'daily_cap': 500, 'reserve_bps': 0, 'reserve_hwm': 100, 'fee_bps': 0, 'reject_penalty': 10, 'escalate_over': 150}"
                ),
                "expected": (
                    3,
                    {"balance": 500, "reserve": 0, "seen_ids": [], "settled_tx": {}, "daily_out": 400},
                    0, 0, 0, 8,
                ),
                "expected_repr": (
                    "(3, {'balance': 500, 'reserve': 0, 'seen_ids': [], 'settled_tx': {}, 'daily_out': 400}, 0, 0, 0, 8)"
                ),
            },
            {
                "label": "debit_limit_breach_reject",
                "args": (
                    {"balance": 10, "reserve": 0, "seen_ids": [], "settled_tx": {}, "daily_out": 0},
                    {"tx_id": "w2", "kind": "DEBIT", "amount": 100, "fx_bps": 0, "ref_id": ""},
                    {"credit_limit": 50, "daily_cap": 500, "reserve_bps": 0, "reserve_hwm": 100, "fee_bps": 0, "reject_penalty": 12, "escalate_over": 500},
                ),
                "args_repr": (
                    "{'balance': 10, 'reserve': 0, 'seen_ids': [], 'settled_tx': {}, 'daily_out': 0}, "
                    "{'tx_id': 'w2', 'kind': 'DEBIT', 'amount': 100, 'fx_bps': 0, 'ref_id': ''}, "
                    "{'credit_limit': 50, 'daily_cap': 500, 'reserve_bps': 0, 'reserve_hwm': 100, 'fee_bps': 0, 'reject_penalty': 12, 'escalate_over': 500}"
                ),
                "expected": (
                    4,
                    {"balance": -2, "reserve": 0, "seen_ids": ["w2"], "settled_tx": {}, "daily_out": 0},
                    0, 0, 12, 0,
                ),
                "expected_repr": (
                    "(4, {'balance': -2, 'reserve': 0, 'seen_ids': ['w2'], 'settled_tx': {}, 'daily_out': 0}, 0, 0, 12, 0)"
                ),
            },
            {
                "label": "full_reversal_clears_tx",
                "args": (
                    {"balance": 300, "reserve": 0, "seen_ids": ["c0"], "settled_tx": {"c0": 100}, "daily_out": 0},
                    {"tx_id": "r1", "kind": "REVERSAL", "amount": 100, "fx_bps": 0, "ref_id": "c0"},
                    {"credit_limit": 50, "daily_cap": 500, "reserve_bps": 0, "reserve_hwm": 100, "fee_bps": 0, "reject_penalty": 10, "escalate_over": 500},
                ),
                "args_repr": (
                    "{'balance': 300, 'reserve': 0, 'seen_ids': ['c0'], 'settled_tx': {'c0': 100}, 'daily_out': 0}, "
                    "{'tx_id': 'r1', 'kind': 'REVERSAL', 'amount': 100, 'fx_bps': 0, 'ref_id': 'c0'}, "
                    "{'credit_limit': 50, 'daily_cap': 500, 'reserve_bps': 0, 'reserve_hwm': 100, 'fee_bps': 0, 'reject_penalty': 10, 'escalate_over': 500}"
                ),
                "expected": (
                    5,
                    {"balance": 200, "reserve": 0, "seen_ids": ["c0", "r1"], "settled_tx": {"c0": 0}, "daily_out": 0},
                    -100, 0, 0, 4,
                ),
                "expected_repr": (
                    "(5, {'balance': 200, 'reserve': 0, 'seen_ids': ['c0', 'r1'], 'settled_tx': {'c0': 0}, 'daily_out': 0}, -100, 0, 0, 4)"
                ),
            },
        ),
    ),
    "evaluate_acl_hop": HelperSpec(
        name="evaluate_acl_hop",
        family="packet_router_acl",
        signature="evaluate_acl_hop(rules, state, packet) -> tuple[int, dict, int, int, int]",
        call_template="action, state, out_port, dscp, audit_mask = {OP}(rules, state, packet)",
        description=(
            "Evaluate one packet against longest-prefix ACL rules (tie-break lowest `id`, `port==0` wildcard) "
            "and token-bucket policing without mutating `state`. Returns 5-tuple "
            "`(action_code, next_state, out_port, dscp_class, audit_mask)` where `action_code` is: "
            "0=FORWARD (deliver to `out_port`), "
            "1=FORWARD_SHAPED (deliver to `out_port` with shaping delay `2 * dscp_class + 1`), "
            "2=NAT_TRANSLATED (deliver to `out_port`, translated traffic), "
            "3=QUARANTINE_MIRROR (NOT delivered/forwarded; log quarantine event), "
            "4=RATE_DROPPED (soft drop due to token exhaustion; failover-eligible), "
            "5=POLICY_DENIED (hard deny or unmatched packet; `out_port==-1`). "
            "`dscp_class` in `0..3` maps to billing weights `(1, 2, 4, 8)`. "
            "Bitmask `audit_mask`: `&1` NAT-rewritten source, `&2` bucket < burst_floor warning, "
            "`&4` critical rule match (abort session on `action_code==5`), "
            "`&8` violations >= alert_thresh (emit security alert)."
        ),
        operand_convention=(
            "Unpack via `action, state, out_port, dscp, audit_mask = {OP}(rules, state, packet)` "
            "(all 5 fields in exact order; `next_state` replaces `state`)."
        ),
        syntax_mask_regex=(
            r"[A-Za-z_][A-Za-z0-9_]*\s*(?:,\s*[A-Za-z_][A-Za-z0-9_]*){{0,4}}\s*=\s*"
            r"{OP}\([^,()]+,\s*[^,()]+,\s*[^,()]+\)"
        ),
        implementation=evaluate_acl_hop,
        cheap_summary_text="",
        boundary_cases=(
            {
                "label": "shaped_burst_warning",
                "args": (
                    [{"id": 1, "prefix": [10], "port": 80, "action": "SHAPE", "out_port": 8080, "dscp": 2, "critical": False}],
                    {"tokens": 5, "burst_floor": 4, "refill": 2, "max_tokens": 10, "violations": 0, "alert_thresh": 2},
                    {"src": [10, 1], "dst_port": 80, "cost": 4},
                ),
                "args_repr": (
                    "[{'id': 1, 'prefix': [10], 'port': 80, 'action': 'SHAPE', 'out_port': 8080, 'dscp': 2, 'critical': False}], "
                    "{'tokens': 5, 'burst_floor': 4, 'refill': 2, 'max_tokens': 10, 'violations': 0, 'alert_thresh': 2}, "
                    "{'src': [10, 1], 'dst_port': 80, 'cost': 4}"
                ),
                "expected": (
                    1,
                    {"tokens": 3, "burst_floor": 4, "refill": 2, "max_tokens": 10, "violations": 0, "alert_thresh": 2},
                    8080, 2, 2,
                ),
                "expected_repr": (
                    "(1, {'tokens': 3, 'burst_floor': 4, 'refill': 2, 'max_tokens': 10, 'violations': 0, 'alert_thresh': 2}, 8080, 2, 2)"
                ),
            },
            {
                "label": "nat_translated",
                "args": (
                    [{"id": 2, "prefix": [192, 168], "port": 0, "action": "NAT", "out_port": 443, "dscp": 1, "critical": False}],
                    {"tokens": 10, "burst_floor": 2, "refill": 1, "max_tokens": 10, "violations": 0, "alert_thresh": 2},
                    {"src": [192, 168, 5], "dst_port": 443, "cost": 3},
                ),
                "args_repr": (
                    "[{'id': 2, 'prefix': [192, 168], 'port': 0, 'action': 'NAT', 'out_port': 443, 'dscp': 1, 'critical': False}], "
                    "{'tokens': 10, 'burst_floor': 2, 'refill': 1, 'max_tokens': 10, 'violations': 0, 'alert_thresh': 2}, "
                    "{'src': [192, 168, 5], 'dst_port': 443, 'cost': 3}"
                ),
                "expected": (
                    2,
                    {"tokens": 7, "burst_floor": 2, "refill": 1, "max_tokens": 10, "violations": 0, "alert_thresh": 2},
                    443, 1, 1,
                ),
                "expected_repr": (
                    "(2, {'tokens': 7, 'burst_floor': 2, 'refill': 1, 'max_tokens': 10, 'violations': 0, 'alert_thresh': 2}, 443, 1, 1)"
                ),
            },
            {
                "label": "quarantine_mirror",
                "args": (
                    [{"id": 3, "prefix": [172], "port": 22, "action": "QUARANTINE", "out_port": 9000, "dscp": 3, "critical": True}],
                    {"tokens": 5, "burst_floor": 2, "refill": 0, "max_tokens": 10, "violations": 0, "alert_thresh": 2},
                    {"src": [172, 16], "dst_port": 22, "cost": 2},
                ),
                "args_repr": (
                    "[{'id': 3, 'prefix': [172], 'port': 22, 'action': 'QUARANTINE', 'out_port': 9000, 'dscp': 3, 'critical': True}], "
                    "{'tokens': 5, 'burst_floor': 2, 'refill': 0, 'max_tokens': 10, 'violations': 0, 'alert_thresh': 2}, "
                    "{'src': [172, 16], 'dst_port': 22, 'cost': 2}"
                ),
                "expected": (
                    3,
                    {"tokens": 5, "burst_floor": 2, "refill": 0, "max_tokens": 10, "violations": 0, "alert_thresh": 2},
                    9000, 3, 4,
                ),
                "expected_repr": (
                    "(3, {'tokens': 5, 'burst_floor': 2, 'refill': 0, 'max_tokens': 10, 'violations': 0, 'alert_thresh': 2}, 9000, 3, 4)"
                ),
            },
            {
                "label": "rate_drop_triggers_alert",
                "args": (
                    [{"id": 1, "prefix": [10], "port": 0, "action": "ALLOW", "out_port": 80, "dscp": 0, "critical": False}],
                    {"tokens": 1, "burst_floor": 2, "refill": 1, "max_tokens": 10, "violations": 1, "alert_thresh": 2},
                    {"src": [10, 9], "dst_port": 80, "cost": 5},
                ),
                "args_repr": (
                    "[{'id': 1, 'prefix': [10], 'port': 0, 'action': 'ALLOW', 'out_port': 80, 'dscp': 0, 'critical': False}], "
                    "{'tokens': 1, 'burst_floor': 2, 'refill': 1, 'max_tokens': 10, 'violations': 1, 'alert_thresh': 2}, "
                    "{'src': [10, 9], 'dst_port': 80, 'cost': 5}"
                ),
                "expected": (
                    4,
                    {"tokens": 2, "burst_floor": 2, "refill": 1, "max_tokens": 10, "violations": 2, "alert_thresh": 2},
                    -1, 0, 8,
                ),
                "expected_repr": (
                    "(4, {'tokens': 2, 'burst_floor': 2, 'refill': 1, 'max_tokens': 10, 'violations': 2, 'alert_thresh': 2}, -1, 0, 8)"
                ),
            },
            {
                "label": "critical_policy_deny",
                "args": (
                    [{"id": 1, "prefix": [10, 99], "port": 0, "action": "DENY", "out_port": 0, "dscp": 0, "critical": True}],
                    {"tokens": 5, "burst_floor": 2, "refill": 0, "max_tokens": 10, "violations": 0, "alert_thresh": 1},
                    {"src": [10, 99, 1], "dst_port": 22, "cost": 1},
                ),
                "args_repr": (
                    "[{'id': 1, 'prefix': [10, 99], 'port': 0, 'action': 'DENY', 'out_port': 0, 'dscp': 0, 'critical': True}], "
                    "{'tokens': 5, 'burst_floor': 2, 'refill': 0, 'max_tokens': 10, 'violations': 0, 'alert_thresh': 1}, "
                    "{'src': [10, 99, 1], 'dst_port': 22, 'cost': 1}"
                ),
                "expected": (
                    5,
                    {"tokens": 5, "burst_floor": 2, "refill": 0, "max_tokens": 10, "violations": 1, "alert_thresh": 1},
                    -1, 0, 12,
                ),
                "expected_repr": (
                    "(5, {'tokens': 5, 'burst_floor': 2, 'refill': 0, 'max_tokens': 10, 'violations': 1, 'alert_thresh': 1}, -1, 0, 12)"
                ),
            },
        ),
    ),
    "step_drone_mission": HelperSpec(
        name="step_drone_mission",
        family="grid_drone_dispatch",
        signature="step_drone_mission(grid_state, drone, cmd) -> tuple[int, dict, dict, int, int, int]",
        call_template="code, grid_state, drone, energy, sdelta, tbits = {OP}(grid_state, drone, cmd)",
        description=(
            "Advance warehouse drone by one command (`N/S/E/W/NE/NW/SE/SW/CHARGE/WAIT`) without mutating inputs, "
            "computing wind-adjusted diagonal/cardinal energy, cargo pickup/dropoff, charging pads, no-fly blocks, "
            "and thermal throttling. Returns 6-tuple "
            "`(outcome_code, next_grid_state, next_drone, energy_used, score_delta, telemetry_bits)` where "
            "`outcome_code` is: 0=MOVED_OK (normal move/pickup/wait; add `score_delta`), "
            "1=DELIVERED_CARGO (cargo dropped off; add `score_delta` AND increment deliveries), "
            "2=CHARGING_HOLD (pad recharge; `energy_used` <= 0 is net recharge, add `score_delta`), "
            "3=NOFLY_BLOCKED (wall or no-fly blocked; increment blocked count; subtract extra `10` penalty ONLY if `telemetry_bits & 2`), "
            "4=THERMAL_THROTTLE (mandatory cooldown tick; increment throttles; skip NEXT queued command if `telemetry_bits & 4`), "
            "5=BATTERY_FAULT (mission aborted; record emergency stop and break immediately). "
            "Bitmask `telemetry_bits`: `&1` carrying cargo after step, `&2` explicit no-fly perimeter hit (triggers `-10`), "
            "`&4` overheated cooldown (skip next queued command), `&8` wind-assisted tailwind step."
        ),
        operand_convention=(
            "Unpack via `code, grid_state, drone, energy, sdelta, tbits = {OP}(grid_state, drone, cmd)` "
            "(all 6 fields in exact order; `next_grid_state` and `next_drone` replace inputs)."
        ),
        syntax_mask_regex=(
            r"[A-Za-z_][A-Za-z0-9_]*\s*(?:,\s*[A-Za-z_][A-Za-z0-9_]*){{0,5}}\s*=\s*"
            r"{OP}\([^,()]+,\s*[^,()]+,\s*[^,()]+\)"
        ),
        implementation=step_drone_mission,
        cheap_summary_text="",
        boundary_cases=(
            {
                "label": "deliver_cargo_tailwind",
                "args": (
                    {"w": 5, "h": 5, "nofly": [], "pads": [], "pickups": [], "dropoffs": [[2, 1]], "wind": [1, 0]},
                    {"x": 1, "y": 1, "battery": 10, "max_battery": 20, "heat": 0, "heat_limit": 5, "carrying": True},
                    "E",
                ),
                "args_repr": (
                    "{'w': 5, 'h': 5, 'nofly': [], 'pads': [], 'pickups': [], 'dropoffs': [[2, 1]], 'wind': [1, 0]}, "
                    "{'x': 1, 'y': 1, 'battery': 10, 'max_battery': 20, 'heat': 0, 'heat_limit': 5, 'carrying': True}, 'E'"
                ),
                "expected": (
                    1,
                    {"w": 5, "h": 5, "nofly": [], "pads": [], "pickups": [], "dropoffs": [], "wind": [1, 0]},
                    {"x": 2, "y": 1, "battery": 7, "max_battery": 20, "heat": 2, "heat_limit": 5, "carrying": False},
                    3, 25, 8,
                ),
                "expected_repr": (
                    "(1, {'w': 5, 'h': 5, 'nofly': [], 'pads': [], 'pickups': [], 'dropoffs': [], 'wind': [1, 0]}, "
                    "{'x': 2, 'y': 1, 'battery': 7, 'max_battery': 20, 'heat': 2, 'heat_limit': 5, 'carrying': False}, 3, 25, 8)"
                ),
            },
            {
                "label": "charging_pad_hold",
                "args": (
                    {"w": 5, "h": 5, "nofly": [], "pads": [[0, 0]], "pickups": [], "dropoffs": [], "wind": [0, 0]},
                    {"x": 0, "y": 0, "battery": 5, "max_battery": 10, "heat": 2, "heat_limit": 5, "carrying": False},
                    "CHARGE",
                ),
                "args_repr": (
                    "{'w': 5, 'h': 5, 'nofly': [], 'pads': [[0, 0]], 'pickups': [], 'dropoffs': [], 'wind': [0, 0]}, "
                    "{'x': 0, 'y': 0, 'battery': 5, 'max_battery': 10, 'heat': 2, 'heat_limit': 5, 'carrying': False}, 'CHARGE'"
                ),
                "expected": (
                    2,
                    {"w": 5, "h": 5, "nofly": [], "pads": [[0, 0]], "pickups": [], "dropoffs": [], "wind": [0, 0]},
                    {"x": 0, "y": 0, "battery": 10, "max_battery": 10, "heat": 0, "heat_limit": 5, "carrying": False},
                    -5, 1, 0,
                ),
                "expected_repr": (
                    "(2, {'w': 5, 'h': 5, 'nofly': [], 'pads': [[0, 0]], 'pickups': [], 'dropoffs': [], 'wind': [0, 0]}, "
                    "{'x': 0, 'y': 0, 'battery': 10, 'max_battery': 10, 'heat': 0, 'heat_limit': 5, 'carrying': False}, -5, 1, 0)"
                ),
            },
            {
                "label": "nofly_perimeter_hit",
                "args": (
                    {"w": 5, "h": 5, "nofly": [[1, 0]], "pads": [], "pickups": [], "dropoffs": [], "wind": [0, 0]},
                    {"x": 0, "y": 0, "battery": 10, "max_battery": 20, "heat": 1, "heat_limit": 5, "carrying": True},
                    "E",
                ),
                "args_repr": (
                    "{'w': 5, 'h': 5, 'nofly': [[1, 0]], 'pads': [], 'pickups': [], 'dropoffs': [], 'wind': [0, 0]}, "
                    "{'x': 0, 'y': 0, 'battery': 10, 'max_battery': 20, 'heat': 1, 'heat_limit': 5, 'carrying': True}, 'E'"
                ),
                "expected": (
                    3,
                    {"w": 5, "h": 5, "nofly": [[1, 0]], "pads": [], "pickups": [], "dropoffs": [], "wind": [0, 0]},
                    {"x": 0, "y": 0, "battery": 10, "max_battery": 20, "heat": 0, "heat_limit": 5, "carrying": True},
                    1, 0, 3,
                ),
                "expected_repr": (
                    "(3, {'w': 5, 'h': 5, 'nofly': [[1, 0]], 'pads': [], 'pickups': [], 'dropoffs': [], 'wind': [0, 0]}, "
                    "{'x': 0, 'y': 0, 'battery': 10, 'max_battery': 20, 'heat': 0, 'heat_limit': 5, 'carrying': True}, 1, 0, 3)"
                ),
            },
            {
                "label": "thermal_throttle_skip",
                "args": (
                    {"w": 5, "h": 5, "nofly": [], "pads": [], "pickups": [], "dropoffs": [], "wind": [0, 0]},
                    {"x": 1, "y": 1, "battery": 10, "max_battery": 20, "heat": 5, "heat_limit": 5, "carrying": False},
                    "E",
                ),
                "args_repr": (
                    "{'w': 5, 'h': 5, 'nofly': [], 'pads': [], 'pickups': [], 'dropoffs': [], 'wind': [0, 0]}, "
                    "{'x': 1, 'y': 1, 'battery': 10, 'max_battery': 20, 'heat': 5, 'heat_limit': 5, 'carrying': False}, 'E'"
                ),
                "expected": (
                    4,
                    {"w": 5, "h": 5, "nofly": [], "pads": [], "pickups": [], "dropoffs": [], "wind": [0, 0]},
                    {"x": 1, "y": 1, "battery": 10, "max_battery": 20, "heat": 2, "heat_limit": 5, "carrying": False},
                    0, -2, 4,
                ),
                "expected_repr": (
                    "(4, {'w': 5, 'h': 5, 'nofly': [], 'pads': [], 'pickups': [], 'dropoffs': [], 'wind': [0, 0]}, "
                    "{'x': 1, 'y': 1, 'battery': 10, 'max_battery': 20, 'heat': 2, 'heat_limit': 5, 'carrying': False}, 0, -2, 4)"
                ),
            },
            {
                "label": "battery_fault_abort",
                "args": (
                    {"w": 5, "h": 5, "nofly": [], "pads": [], "pickups": [], "dropoffs": [], "wind": [-1, 0]},
                    {"x": 1, "y": 1, "battery": 2, "max_battery": 20, "heat": 0, "heat_limit": 5, "carrying": False},
                    "E",
                ),
                "args_repr": (
                    "{'w': 5, 'h': 5, 'nofly': [], 'pads': [], 'pickups': [], 'dropoffs': [], 'wind': [-1, 0]}, "
                    "{'x': 1, 'y': 1, 'battery': 2, 'max_battery': 20, 'heat': 0, 'heat_limit': 5, 'carrying': False}, 'E'"
                ),
                "expected": (
                    5,
                    {"w": 5, "h": 5, "nofly": [], "pads": [], "pickups": [], "dropoffs": [], "wind": [-1, 0]},
                    {"x": 1, "y": 1, "battery": 0, "max_battery": 20, "heat": 0, "heat_limit": 5, "carrying": False},
                    4, -20, 0,
                ),
                "expected_repr": (
                    "(5, {'w': 5, 'h': 5, 'nofly': [], 'pads': [], 'pickups': [], 'dropoffs': [], 'wind': [-1, 0]}, "
                    "{'x': 1, 'y': 1, 'battery': 0, 'max_battery': 20, 'heat': 0, 'heat_limit': 5, 'carrying': False}, 4, -20, 0)"
                ),
            },
        ),
    ),
}

# Register into global HELPER_SPECS so verifier/SingleBindRegistry/adapter see them transparently.
for _hname, _hspec in SUMMARY_HOSTILE_HELPER_SPECS.items():
    if _hname not in HELPER_SPECS:
        HELPER_SPECS[_hname] = _hspec


# ---------------------------------------------------------------------------
# 3. Complete self-contained problem specifications (fair to `no_helper`)
# ---------------------------------------------------------------------------

_LEDGER_SPEC_TEXT = (
    "Multi-currency wire clearing rules (do not mutate inputs; banker's half-even rounding for basis points "
    "`round_bps(amount, bps)` dividing `abs(amount)*bps` by `10000`, ties to even): "
    "ledger has `balance`, `reserve`, `seen_ids`, `settled_tx`, `daily_out`; entry has `tx_id`, `kind` "
    "(`CREDIT`/`DEBIT`/`REVERSAL`), `amount`, `fx_bps`, `ref_id`; policy has `credit_limit`, `daily_cap`, "
    "`reserve_bps`, `reserve_hwm`, `fee_bps`, `reject_penalty`, `escalate_over`. "
    "If `tx_id` is already in `seen_ids`, ignore as duplicate (no fee, no balance/counter change). "
    "Otherwise record `tx_id` in `seen_ids`; `fx_fee = round_bps(amount, fx_bps)` if `fx_bps > 0` else 0 "
    "(FX-flagged iff `fx_bps > 0`); escalation-flagged iff `abs(amount) > escalate_over`. "
    "For `REVERSAL`: look up `orig = settled_tx.get(ref_id, 0)`; if `orig <= 0`, hard-reject (subtract "
    "`reject_penalty` from balance, fee=`reject_penalty`); else reverse `rev = min(amount, orig)`, subtract "
    "`rev` from `settled_tx[ref_id]` and `balance`, charge `fx_fee`, and mark full-reversal iff remaining "
    "`settled_tx[ref_id] == 0`. "
    "For `DEBIT`: `total_fee = round_bps(amount, fee_bps) + fx_fee`; if `balance - amount - total_fee < -credit_limit`, "
    "hard-reject (subtract `reject_penalty`, fee=`reject_penalty`); else if `daily_out + amount > daily_cap`, "
    "soft-hold for retry (remove `tx_id` from `seen_ids`, zero fee/balance change); else post debit (`balance -= amount + total_fee`, "
    "`daily_out += amount`, `settled_tx[tx_id] = amount`). "
    "For `CREDIT`: `total_fee = round_bps(amount, fee_bps) + fx_fee`, `resv = round_bps(amount, reserve_bps)`, "
    "`net = amount - total_fee`, `balance += net - resv`, `reserve += resv`, `settled_tx[tx_id] = amount`; "
    "audit-flagged iff `reserve >= reserve_hwm`; partial-hold iff `resv > 0`."
)

_ACL_SPEC_TEXT = (
    "Stateful longest-prefix ACL + token-bucket rules (do not mutate `state`): "
    "`state` has `tokens`, `burst_floor`, `refill`, `max_tokens`, `violations`, `alert_thresh`; "
    "each packet has `src` (list of ints), `dst_port`, `cost`; each rule has `id`, `prefix`, `port` (`0`=wildcard), "
    "`action` (`ALLOW`/`SHAPE`/`NAT`/`QUARANTINE`/`DENY`), `out_port`, `dscp` (`0..3`, billing weights `(1,2,4,8)`), `critical`. "
    "For each packet: first refill `tokens = min(max_tokens, tokens + refill)`. "
    "Match rules where `src[:len(prefix)] == prefix` and (`port == 0` or `port == dst_port`); pick longest `prefix` "
    "(tie-break lowest `id`). Unmatched or `DENY`: hard policy-deny (`violations += 1`; alert if `violations >= alert_thresh`; "
    "critical-abort if matched rule has `critical=True`). "
    "`QUARANTINE`: mirror to quarantine (NOT forwarded/delivered; no token deduction). "
    "`ALLOW`/`SHAPE`/`NAT`: if `tokens < cost`, soft rate-drop (`violations += 1`, alert if `violations >= alert_thresh`); "
    "else `tokens -= cost` (burst-warning if `tokens < burst_floor`), deliver to `out_port` (`SHAPE` adds shaping delay "
    "`2*dscp + 1`, `NAT` counts as NAT-translated)."
)

_DRONE_SPEC_TEXT = (
    "Grid drone dispatch rules (do not mutate inputs): `grid_state` has `w`, `h`, `nofly`, `pads`, `pickups`, `dropoffs`, "
    "`wind=[wx,wy]`; `drone` has `x`, `y`, `battery`, `max_battery`, `heat`, `heat_limit`, `carrying`; "
    "`cmd` in `N/S/E/W/NE/NW/SE/SW/CHARGE/WAIT` (`N=(0,-1), S=(0,1), E=(1,0), W=(-1,0)`). "
    "If `heat >= heat_limit` BEFORE executing `cmd`: mandatory thermal cooldown (`heat = max(0, heat - 3)`, energy=0, "
    "score_delta=-2, skip the NEXT queued command). "
    "Else if `cmd == 'CHARGE'` on a pad: `gain = min(max_battery - battery, 8)`, `battery += gain`, `heat = max(0, heat - 2)`, "
    "energy_used=`-gain`, score_delta=`+1` (charging hold). "
    "Else if `cmd == 'CHARGE'` off-pad or `cmd == 'WAIT'`: cool heat (`-1` off-pad / `-2` wait); if `battery < 1` battery fault "
    "(`battery=0`, energy=1, score=-20, abort), else `battery -= 1`, energy=1, score=0. "
    "Else move `(nx, ny) = (x+dx, y+dy)`: if out of bounds or in `nofly`, blocked (stay put, `heat = max(0, heat - 1)`, energy=1, "
    "score=0, plus caller applies `-10` penalty ONLY when hitting an explicit `nofly` cell). "
    "Otherwise `energy = max(1, (3 if diag else 2) + (2 if carrying else 0) + (-1 if dot(d,wind)>0 else (2 if dot(d,wind)<0 else 0)))` "
    "(tailwind if `dot > 0`). If `battery < energy`: battery fault (`battery=0`, score=-20, abort). "
    "Else move, `battery -= energy`, `heat += (2 if diag else 1) + (1 if carrying else 0)`; if not carrying and cell in `pickups`, "
    "remove pickup, `carrying=True`, score=+5; else if carrying and cell in `dropoffs`, remove dropoff, `carrying=False`, "
    "deliver (+1 delivery, score=+25); else score=+1."
)


# ---------------------------------------------------------------------------
# Helper fixtures for deterministic test case construction
# ---------------------------------------------------------------------------

def _make_led_policy() -> dict[str, Any]:
    return {
        "credit_limit": 50,
        "daily_cap": 200,
        "reserve_bps": 1000,
        "reserve_hwm": 30,
        "fee_bps": 50,
        "reject_penalty": 15,
        "escalate_over": 300,
    }


def _make_led_init(bal: int = 100, resv: int = 0) -> dict[str, Any]:
    return {"balance": bal, "reserve": resv, "seen_ids": [], "settled_tx": {}, "daily_out": 0}


def _ref_led_01(ledger: dict[str, Any], entries: list[dict[str, Any]], policy: dict[str, Any], strict_mode: bool) -> list[int]:
    settled = 0
    pending_resv = 0
    fees = 0
    rejects = 0
    audits = 0
    halted = 0
    for entry in entries:
        status, ledger, net_delta, reserve_delta, fee_charged, flags = reconcile_wire_entry(ledger, entry, policy)
        if status == 0:
            settled += 1
            fees += fee_charged
        elif status == 1:
            settled += 1
            pending_resv += reserve_delta
            fees += fee_charged
        elif status == 4:
            rejects += 1
            fees += fee_charged
        elif status == 5:
            fees += fee_charged
            if flags & 4:
                settled -= 1
        if flags & 2:
            audits += 1
        if strict_mode and (flags & 8):
            halted = 1
            break
    return [ledger["balance"], settled, pending_resv, fees, rejects, audits, halted]


def _ref_led_02(ledger: dict[str, Any], entries: list[dict[str, Any]], policy: dict[str, Any]) -> list[int]:
    retry_q = []
    fx_cnt = 0
    cashflow = 0
    full_revs = 0
    for entry in entries:
        status, ledger, net_delta, reserve_delta, fee_charged, flags = reconcile_wire_entry(ledger, entry, policy)
        if status == 3:
            retry_q.append(entry)
        elif status == 1:
            cashflow += net_delta - reserve_delta
        elif status in (0, 5):
            cashflow += net_delta
            if status == 5 and (flags & 4):
                full_revs += 1
        if status != 2 and (flags & 1):
            fx_cnt += 1
    ledger = dict(ledger)
    ledger["daily_out"] = 0
    rem_retries = 0
    for entry in retry_q:
        status, ledger, net_delta, reserve_delta, fee_charged, flags = reconcile_wire_entry(ledger, entry, policy)
        if status == 3:
            rem_retries += 1
        elif status == 1:
            cashflow += net_delta - reserve_delta
        elif status in (0, 5):
            cashflow += net_delta
            if status == 5 and (flags & 4):
                full_revs += 1
        if status != 2 and (flags & 1):
            fx_cnt += 1
    return [ledger["balance"], fx_cnt, cashflow, rem_retries, full_revs]


def _ref_led_03(init_ledger: dict[str, Any], corridor_a: list[dict[str, Any]], corridor_b: list[dict[str, Any]], policy: dict[str, Any]) -> list[int]:
    la = init_ledger
    pen_a = 0
    esc_a = 0
    dup_a = 0
    for entry in corridor_a:
        status, la, net_delta, reserve_delta, fee_charged, flags = reconcile_wire_entry(la, entry, policy)
        if status == 4:
            pen_a += fee_charged
        if status == 2:
            dup_a += 1
        if flags & 8:
            esc_a += 1
    lb = init_ledger
    pen_b = 0
    esc_b = 0
    dup_b = 0
    for entry in corridor_b:
        status, lb, net_delta, reserve_delta, fee_charged, flags = reconcile_wire_entry(lb, entry, policy)
        if status == 4:
            pen_b += fee_charged
        if status == 2:
            dup_b += 1
        if flags & 8:
            esc_b += 1
    avail_a = la["balance"] + la["reserve"]
    avail_b = lb["balance"] + lb["reserve"]
    return [avail_a, pen_a, esc_a, dup_a, avail_b, pen_b, esc_b, dup_b, 1 if avail_a >= avail_b else 2]


def _ref_acl_01(rules: list[dict[str, Any]], state: dict[str, Any], packets: list[dict[str, Any]]) -> list[int]:
    weights = (1, 2, 4, 8)
    weighted = 0
    delay = 0
    quar = 0
    rdrops = 0
    alerts = 0
    aborted = 0
    for pkt in packets:
        action, state, out_port, dscp, audit_mask = evaluate_acl_hop(rules, state, pkt)
        if audit_mask & 8:
            alerts += 1
        if action == 0:
            weighted += weights[dscp]
        elif action == 1:
            weighted += weights[dscp]
            delay += 2 * dscp + 1
        elif action == 2:
            weighted += weights[dscp]
        elif action == 3:
            quar += 1
        elif action == 4:
            rdrops += 1
        elif action == 5:
            if audit_mask & 4:
                aborted = 1
                break
    return [weighted, delay, quar, rdrops, alerts, aborted]


def _ref_acl_02(
    rules_in: list[dict[str, Any]],
    state_in: dict[str, Any],
    rules_out: list[dict[str, Any]],
    state_out: dict[str, Any],
    packets: list[dict[str, Any]],
) -> list[int]:
    eg_direct = 0
    eg_nat = 0
    bursts = 0
    quars = 0
    denies = 0
    for pkt in packets:
        act1, state_in, out_port, dscp1, mask1 = evaluate_acl_hop(rules_in, state_in, pkt)
        if mask1 & 2:
            bursts += 1
        if act1 == 3:
            quars += 1
        elif act1 == 5:
            denies += 1
        elif act1 in (0, 1, 2):
            fwd_pkt = {"src": pkt["src"], "dst_port": out_port, "cost": pkt["cost"]}
            act2, state_out, out_port2, dscp2, mask2 = evaluate_acl_hop(rules_out, state_out, fwd_pkt)
            if mask2 & 2:
                bursts += 1
            if act2 in (0, 1):
                eg_direct += 1
            elif act2 == 2:
                eg_nat += 1
            elif act2 == 3:
                quars += 1
            elif act2 == 5:
                denies += 1
    return [eg_direct, eg_nat, bursts, quars, denies]


def _ref_acl_03(
    rules_a: list[dict[str, Any]],
    state_a: dict[str, Any],
    rules_b: list[dict[str, Any]],
    state_b: dict[str, Any],
    packets: list[dict[str, Any]],
) -> list[int]:
    ports_sum = 0
    nat_cnt = 0
    failover_deliv = 0
    backup_drops = 0
    crit_aborts = 0
    for pkt in packets:
        act, state_a, out_port, dscp, mask = evaluate_acl_hop(rules_a, state_a, pkt)
        if act in (0, 1, 2):
            ports_sum += out_port
            if act == 2:
                nat_cnt += 1
        elif act == 5 and (mask & 4):
            crit_aborts += 1
            break
        elif act == 4:
            act_b, state_b, out_b, dscp_b, mask_b = evaluate_acl_hop(rules_b, state_b, pkt)
            if act_b in (0, 1, 2):
                ports_sum += out_b
                failover_deliv += 1
                if act_b == 2:
                    nat_cnt += 1
            elif act_b == 4:
                backup_drops += 1
            elif act_b == 5 and (mask_b & 4):
                crit_aborts += 1
                break
    return [ports_sum, nat_cnt, failover_deliv, backup_drops, crit_aborts]


def _ref_drn_01(grid_state: dict[str, Any], drone: dict[str, Any], commands: list[str]) -> list[int]:
    total_score = 0
    deliveries = 0
    net_energy = 0
    blocked = 0
    throttles = 0
    tailwinds = 0
    emerg = 0
    idx = 0
    while idx < len(commands):
        code, grid_state, drone, energy, sdelta, tbits = step_drone_mission(grid_state, drone, commands[idx])
        total_score += sdelta
        net_energy += energy
        if tbits & 8:
            tailwinds += 1
        if code == 1:
            deliveries += 1
        elif code == 3:
            blocked += 1
            if tbits & 2:
                total_score -= 10
        elif code == 4:
            throttles += 1
            if tbits & 4:
                idx += 1
        elif code == 5:
            emerg = 1
            break
        idx += 1
    return [total_score, deliveries, net_energy, blocked, throttles, tailwinds, emerg]


def _ref_drn_02(
    grid_state: dict[str, Any],
    drone: dict[str, Any],
    leg1_cmds: list[str],
    leg2_cmds: list[str],
) -> list[int]:
    score = 0
    delivs = 0
    recharges = 0
    aborted = 0
    last_carry = 1 if drone["carrying"] else 0
    idx = 0
    while idx < len(leg1_cmds):
        code, grid_state, drone, energy, sdelta, tbits = step_drone_mission(grid_state, drone, leg1_cmds[idx])
        score += sdelta
        last_carry = 1 if (tbits & 1) else 0
        if code == 1:
            delivs += 1
        elif code == 2:
            recharges += 1
        elif code == 3 and (tbits & 2):
            score -= 10
        elif code == 4 and (tbits & 4):
            idx += 1
        elif code == 5:
            aborted = 1
            break
        idx += 1
    if not aborted:
        idx = 0
        while idx < len(leg2_cmds):
            code, grid_state, drone, energy, sdelta, tbits = step_drone_mission(grid_state, drone, leg2_cmds[idx])
            score += sdelta
            last_carry = 1 if (tbits & 1) else 0
            if code == 1:
                delivs += 1
            elif code == 2:
                recharges += 1
            elif code == 3 and (tbits & 2):
                score -= 10
            elif code == 4 and (tbits & 4):
                idx += 1
            elif code == 5:
                aborted = 1
                break
            idx += 1
    return [score, delivs, recharges, last_carry, aborted]


def _ref_drn_03(
    init_grid: dict[str, Any],
    init_drone: dict[str, Any],
    route_a: list[str],
    route_b: list[str],
) -> list[int]:
    ga, da = init_grid, init_drone
    sa, dela, aba = 0, 0, 0
    idx = 0
    while idx < len(route_a):
        code, ga, da, energy, sdelta, tbits = step_drone_mission(ga, da, route_a[idx])
        sa += sdelta
        if code == 1:
            dela += 1
        elif code == 3 and (tbits & 2):
            sa -= 10
        elif code == 4 and (tbits & 4):
            idx += 1
        elif code == 5:
            aba = 1
            break
        idx += 1
    gb, db = init_grid, init_drone
    sb, delb, abb = 0, 0, 0
    idx = 0
    while idx < len(route_b):
        code, gb, db, energy, sdelta, tbits = step_drone_mission(gb, db, route_b[idx])
        sb += sdelta
        if code == 1:
            delb += 1
        elif code == 3 and (tbits & 2):
            sb -= 10
        elif code == 4 and (tbits & 4):
            idx += 1
        elif code == 5:
            abb = 1
            break
        idx += 1
    winner = 1 if (1 - aba, dela, sa) >= (1 - abb, delb, sb) else 2
    return [sa, dela, sb, delb, winner]


# ---------------------------------------------------------------------------
# Build deterministic verified test cases via reference functions
# ---------------------------------------------------------------------------

def _build_summary_hostile_problems() -> list[dict[str, Any]]:
    pol = _make_led_policy()

    # Ledger test cases
    l1_c1 = [_make_led_init(100, 15), [
        {"tx_id": "t1", "kind": "CREDIT", "amount": 200, "fx_bps": 100, "ref_id": ""},
        {"tx_id": "t1", "kind": "CREDIT", "amount": 200, "fx_bps": 100, "ref_id": ""},
        {"tx_id": "t2", "kind": "DEBIT", "amount": 150, "fx_bps": 0, "ref_id": ""},
        {"tx_id": "t3", "kind": "DEBIT", "amount": 100, "fx_bps": 0, "ref_id": ""},
        {"tx_id": "t4", "kind": "REVERSAL", "amount": 200, "fx_bps": 0, "ref_id": "t1"},
    ], pol, False]
    l1_c2 = [_make_led_init(20, 0), [
        {"tx_id": "a1", "kind": "DEBIT", "amount": 120, "fx_bps": 0, "ref_id": ""},
        {"tx_id": "a2", "kind": "CREDIT", "amount": 400, "fx_bps": 50, "ref_id": ""},
        {"tx_id": "a3", "kind": "DEBIT", "amount": 50, "fx_bps": 0, "ref_id": ""},
    ], pol, True]
    l1_c3 = [_make_led_init(80, 25), [
        {"tx_id": "b1", "kind": "CREDIT", "amount": 100, "fx_bps": 50, "ref_id": ""},
        {"tx_id": "b2", "kind": "REVERSAL", "amount": 50, "fx_bps": 100, "ref_id": "b1"},
        {"tx_id": "b3", "kind": "REVERSAL", "amount": 50, "fx_bps": 0, "ref_id": "missing"},
    ], pol, False]
    l1_h1 = [_make_led_init(0, 0), [], pol, True]
    l1_h2 = [_make_led_init(300, 0), [
        {"tx_id": "h1", "kind": "CREDIT", "amount": 350, "fx_bps": 0, "ref_id": ""},
        {"tx_id": "h2", "kind": "DEBIT", "amount": 250, "fx_bps": 0, "ref_id": ""},
        {"tx_id": "h3", "kind": "REVERSAL", "amount": 350, "fx_bps": 0, "ref_id": "h1"},
    ], pol, False]
    l1_h3 = [_make_led_init(50, 20), [
        {"tx_id": "k1", "kind": "CREDIT", "amount": 100, "fx_bps": 25, "ref_id": ""},
        {"tx_id": "k2", "kind": "CREDIT", "amount": 500, "fx_bps": 0, "ref_id": ""},
        {"tx_id": "k3", "kind": "DEBIT", "amount": 20, "fx_bps": 0, "ref_id": ""},
    ], pol, True]

    l2_c1 = [_make_led_init(500, 0), [
        {"tx_id": "d1", "kind": "DEBIT", "amount": 150, "fx_bps": 100, "ref_id": ""},
        {"tx_id": "d2", "kind": "DEBIT", "amount": 120, "fx_bps": 50, "ref_id": ""},
        {"tx_id": "d3", "kind": "CREDIT", "amount": 100, "fx_bps": 50, "ref_id": ""},
        {"tx_id": "d3", "kind": "CREDIT", "amount": 100, "fx_bps": 50, "ref_id": ""},
        {"tx_id": "d4", "kind": "REVERSAL", "amount": 100, "fx_bps": 0, "ref_id": "d3"},
    ], pol]
    l2_c2 = [_make_led_init(600, 0), [
        {"tx_id": "e1", "kind": "DEBIT", "amount": 180, "fx_bps": 0, "ref_id": ""},
        {"tx_id": "e2", "kind": "DEBIT", "amount": 150, "fx_bps": 100, "ref_id": ""},
        {"tx_id": "e3", "kind": "DEBIT", "amount": 100, "fx_bps": 0, "ref_id": ""},
    ], pol]
    l2_c3 = [_make_led_init(200, 0), [
        {"tx_id": "f1", "kind": "CREDIT", "amount": 250, "fx_bps": 200, "ref_id": ""},
        {"tx_id": "f2", "kind": "REVERSAL", "amount": 100, "fx_bps": 100, "ref_id": "f1"},
        {"tx_id": "f3", "kind": "REVERSAL", "amount": 150, "fx_bps": 0, "ref_id": "f1"},
    ], pol]
    l2_h1 = [_make_led_init(50, 0), [
        {"tx_id": "g1", "kind": "DEBIT", "amount": 120, "fx_bps": 100, "ref_id": ""},
    ], pol]
    l2_h2 = [_make_led_init(700, 0), [
        {"tx_id": "m1", "kind": "DEBIT", "amount": 190, "fx_bps": 50, "ref_id": ""},
        {"tx_id": "m2", "kind": "DEBIT", "amount": 190, "fx_bps": 50, "ref_id": ""},
        {"tx_id": "m3", "kind": "DEBIT", "amount": 190, "fx_bps": 50, "ref_id": ""},
    ], pol]

    l3_c1 = [_make_led_init(100, 0), [
        {"tx_id": "x1", "kind": "CREDIT", "amount": 400, "fx_bps": 50, "ref_id": ""},
        {"tx_id": "x1", "kind": "CREDIT", "amount": 400, "fx_bps": 50, "ref_id": ""},
        {"tx_id": "x2", "kind": "REVERSAL", "amount": 50, "fx_bps": 0, "ref_id": "bad"},
    ], [
        {"tx_id": "y1", "kind": "CREDIT", "amount": 250, "fx_bps": 0, "ref_id": ""},
        {"tx_id": "y2", "kind": "DEBIT", "amount": 50, "fx_bps": 0, "ref_id": ""},
    ], pol]
    l3_c2 = [_make_led_init(10, 0), [
        {"tx_id": "p1", "kind": "DEBIT", "amount": 100, "fx_bps": 0, "ref_id": ""},
        {"tx_id": "p2", "kind": "DEBIT", "amount": 100, "fx_bps": 0, "ref_id": ""},
    ], [
        {"tx_id": "q1", "kind": "CREDIT", "amount": 320, "fx_bps": 100, "ref_id": ""},
        {"tx_id": "q1", "kind": "CREDIT", "amount": 320, "fx_bps": 100, "ref_id": ""},
    ], pol]
    l3_c3 = [_make_led_init(100, 0), [
        {"tx_id": "u1", "kind": "CREDIT", "amount": 100, "fx_bps": 0, "ref_id": ""},
    ], [
        {"tx_id": "v1", "kind": "CREDIT", "amount": 100, "fx_bps": 0, "ref_id": ""},
    ], pol]
    l3_h1 = [_make_led_init(50, 0), [], [
        {"tx_id": "z1", "kind": "DEBIT", "amount": 150, "fx_bps": 0, "ref_id": ""},
    ], pol]
    l3_h2 = [_make_led_init(200, 10), [
        {"tx_id": "r1", "kind": "CREDIT", "amount": 500, "fx_bps": 100, "ref_id": ""},
        {"tx_id": "r2", "kind": "DEBIT", "amount": 180, "fx_bps": 0, "ref_id": ""},
    ], [
        {"tx_id": "s1", "kind": "CREDIT", "amount": 350, "fx_bps": 0, "ref_id": ""},
        {"tx_id": "s2", "kind": "REVERSAL", "amount": 200, "fx_bps": 0, "ref_id": "s1"},
        {"tx_id": "s1", "kind": "CREDIT", "amount": 350, "fx_bps": 0, "ref_id": ""},
    ], pol]

    # ACL test cases
    acl_rules_1 = [
        {"id": 10, "prefix": [10], "port": 0, "action": "ALLOW", "out_port": 80, "dscp": 1, "critical": False},
        {"id": 2, "prefix": [10, 1], "port": 443, "action": "SHAPE", "out_port": 8443, "dscp": 2, "critical": False},
        {"id": 3, "prefix": [10, 2], "port": 0, "action": "NAT", "out_port": 5000, "dscp": 3, "critical": False},
        {"id": 4, "prefix": [10, 9], "port": 22, "action": "QUARANTINE", "out_port": 9999, "dscp": 3, "critical": False},
        {"id": 5, "prefix": [10, 99], "port": 0, "action": "DENY", "out_port": 0, "dscp": 0, "critical": True},
    ]
    acl_st_1 = {"tokens": 6, "burst_floor": 4, "refill": 2, "max_tokens": 10, "violations": 0, "alert_thresh": 2}
    a1_c1 = [acl_rules_1, acl_st_1, [
        {"src": [10, 1, 5], "dst_port": 443, "cost": 3},
        {"src": [10, 2, 1], "dst_port": 80, "cost": 4},
        {"src": [10, 9, 1], "dst_port": 22, "cost": 2},
        {"src": [10, 5, 1], "dst_port": 80, "cost": 10},
        {"src": [99, 1], "dst_port": 80, "cost": 1},
    ]]
    a1_c2 = [acl_rules_1, acl_st_1, [
        {"src": [10, 3], "dst_port": 80, "cost": 2},
        {"src": [10, 99, 4], "dst_port": 80, "cost": 1},
        {"src": [10, 2, 1], "dst_port": 80, "cost": 1},
    ]]
    a1_c3 = [acl_rules_1, {"tokens": 2, "burst_floor": 3, "refill": 1, "max_tokens": 8, "violations": 1, "alert_thresh": 2}, [
        {"src": [10, 1], "dst_port": 443, "cost": 5},
        {"src": [10, 1], "dst_port": 443, "cost": 2},
        {"src": [10, 9], "dst_port": 22, "cost": 1},
    ]]
    a1_h1 = [acl_rules_1, acl_st_1, []]
    a1_h2 = [acl_rules_1, {"tokens": 10, "burst_floor": 2, "refill": 0, "max_tokens": 10, "violations": 0, "alert_thresh": 1}, [
        {"src": [10, 1], "dst_port": 443, "cost": 2},
        {"src": [10, 2], "dst_port": 80, "cost": 2},
        {"src": [10, 99], "dst_port": 22, "cost": 1},
        {"src": [10, 1], "dst_port": 443, "cost": 1},
    ]]

    acl_rules_out = [
        {"id": 1, "prefix": [10], "port": 8443, "action": "NAT", "out_port": 443, "dscp": 2, "critical": False},
        {"id": 2, "prefix": [10], "port": 5000, "action": "QUARANTINE", "out_port": 9000, "dscp": 1, "critical": False},
        {"id": 3, "prefix": [10], "port": 80, "action": "ALLOW", "out_port": 80, "dscp": 0, "critical": False},
    ]
    a2_c1 = [acl_rules_1, acl_st_1, acl_rules_out, acl_st_1, [
        {"src": [10, 1, 2], "dst_port": 443, "cost": 3},
        {"src": [10, 2, 2], "dst_port": 80, "cost": 3},
        {"src": [10, 3, 2], "dst_port": 80, "cost": 3},
        {"src": [10, 9, 2], "dst_port": 22, "cost": 1},
    ]]
    a2_c2 = [acl_rules_1, {"tokens": 3, "burst_floor": 4, "refill": 1, "max_tokens": 10, "violations": 0, "alert_thresh": 2},
             acl_rules_out, {"tokens": 4, "burst_floor": 3, "refill": 1, "max_tokens": 10, "violations": 0, "alert_thresh": 2}, [
        {"src": [10, 1], "dst_port": 443, "cost": 3},
        {"src": [10, 99], "dst_port": 80, "cost": 1},
        {"src": [10, 3], "dst_port": 80, "cost": 1},
    ]]
    a2_c3 = [acl_rules_1, acl_st_1, [{"id": 1, "prefix": [10], "port": 80, "action": "DENY", "out_port": 0, "dscp": 0, "critical": False}], acl_st_1, [
        {"src": [10, 3], "dst_port": 80, "cost": 2},
        {"src": [10, 2], "dst_port": 80, "cost": 2},
    ]]
    a2_h1 = [acl_rules_1, acl_st_1, acl_rules_out, acl_st_1, []]
    a2_h2 = [acl_rules_1, {"tokens": 8, "burst_floor": 5, "refill": 1, "max_tokens": 10, "violations": 0, "alert_thresh": 2},
             acl_rules_out, {"tokens": 8, "burst_floor": 5, "refill": 1, "max_tokens": 10, "violations": 0, "alert_thresh": 2}, [
        {"src": [10, 1], "dst_port": 443, "cost": 4},
        {"src": [10, 1], "dst_port": 443, "cost": 4},
        {"src": [10, 2], "dst_port": 80, "cost": 2},
    ]]

    acl_rules_b = [
        {"id": 1, "prefix": [10, 1], "port": 0, "action": "NAT", "out_port": 7001, "dscp": 2, "critical": False},
        {"id": 2, "prefix": [10], "port": 0, "action": "ALLOW", "out_port": 7000, "dscp": 1, "critical": False},
        {"id": 3, "prefix": [10, 88], "port": 0, "action": "DENY", "out_port": 0, "dscp": 0, "critical": True},
    ]
    a3_c1 = [acl_rules_1, {"tokens": 2, "burst_floor": 2, "refill": 1, "max_tokens": 6, "violations": 0, "alert_thresh": 2},
             acl_rules_b, {"tokens": 8, "burst_floor": 2, "refill": 1, "max_tokens": 10, "violations": 0, "alert_thresh": 2}, [
        {"src": [10, 1], "dst_port": 443, "cost": 5},
        {"src": [10, 2], "dst_port": 80, "cost": 2},
        {"src": [10, 3], "dst_port": 80, "cost": 6},
    ]]
    a3_c2 = [acl_rules_1, {"tokens": 1, "burst_floor": 2, "refill": 0, "max_tokens": 6, "violations": 0, "alert_thresh": 2},
             acl_rules_b, {"tokens": 1, "burst_floor": 2, "refill": 0, "max_tokens": 6, "violations": 0, "alert_thresh": 2}, [
        {"src": [10, 3], "dst_port": 80, "cost": 4},
        {"src": [10, 99], "dst_port": 80, "cost": 1},
        {"src": [10, 1], "dst_port": 443, "cost": 1},
    ]]
    a3_c3 = [acl_rules_1, {"tokens": 1, "burst_floor": 2, "refill": 0, "max_tokens": 6, "violations": 0, "alert_thresh": 2},
             acl_rules_b, {"tokens": 8, "burst_floor": 2, "refill": 0, "max_tokens": 10, "violations": 0, "alert_thresh": 2}, [
        {"src": [10, 88], "dst_port": 80, "cost": 5},
        {"src": [10, 1], "dst_port": 443, "cost": 2},
    ]]
    a3_h1 = [acl_rules_1, acl_st_1, acl_rules_b, acl_st_1, []]
    a3_h2 = [acl_rules_1, {"tokens": 3, "burst_floor": 2, "refill": 1, "max_tokens": 6, "violations": 0, "alert_thresh": 2},
             acl_rules_b, {"tokens": 4, "burst_floor": 2, "refill": 1, "max_tokens": 6, "violations": 0, "alert_thresh": 2}, [
        {"src": [10, 1], "dst_port": 443, "cost": 4},
        {"src": [10, 1], "dst_port": 443, "cost": 5},
        {"src": [10, 3], "dst_port": 80, "cost": 5},
    ]]

    # Drone test cases
    dg1 = {"w": 5, "h": 5, "nofly": [[2, 0]], "pads": [[0, 0], [3, 1]], "pickups": [[1, 0]], "dropoffs": [[2, 1]], "wind": [1, 0]}
    dd1 = {"x": 0, "y": 0, "battery": 12, "max_battery": 20, "heat": 0, "heat_limit": 4, "carrying": False}
    d1_c1 = [dg1, dd1, ["E", "E", "SE", "E", "CHARGE", "W"]]
    d1_c2 = [dg1, {"x": 0, "y": 0, "battery": 15, "max_battery": 20, "heat": 3, "heat_limit": 4, "carrying": False},
             ["E", "SE", "N", "E", "W"]]
    d1_c3 = [dg1, {"x": 0, "y": 0, "battery": 3, "max_battery": 20, "heat": 0, "heat_limit": 4, "carrying": False},
             ["E", "W", "W", "E"]]
    d1_h1 = [dg1, dd1, []]
    d1_h2 = [dg1, {"x": 0, "y": 0, "battery": 14, "max_battery": 20, "heat": 0, "heat_limit": 3, "carrying": False},
             ["W", "E", "E", "SE", "S", "E"]]

    dg2 = {"w": 6, "h": 6, "nofly": [[1, 1]], "pads": [[0, 0], [2, 0]], "pickups": [[1, 0], [3, 0]], "dropoffs": [[2, 0], [4, 0]], "wind": [1, 0]}
    dd2 = {"x": 0, "y": 0, "battery": 10, "max_battery": 20, "heat": 0, "heat_limit": 4, "carrying": False}
    d2_c1 = [dg2, dd2, ["E", "S", "E", "CHARGE"], ["E", "E", "E"]]
    d2_c2 = [dg2, {"x": 0, "y": 0, "battery": 2, "max_battery": 20, "heat": 0, "heat_limit": 4, "carrying": False},
             ["E", "E"], ["CHARGE", "E"]]
    d2_c3 = [dg2, {"x": 0, "y": 0, "battery": 18, "max_battery": 20, "heat": 2, "heat_limit": 4, "carrying": False},
             ["E", "E", "E", "E"], ["E", "CHARGE"]]
    d2_h1 = [dg2, dd2, ["CHARGE"], []]
    d2_h2 = [dg2, {"x": 0, "y": 0, "battery": 16, "max_battery": 20, "heat": 0, "heat_limit": 3, "carrying": False},
             ["E", "SE", "E"], ["W", "E", "E"]]

    d3_c1 = [dg2, dd2, ["E", "E", "CHARGE", "E", "E"], ["E", "S", "E", "E"]]
    d3_c2 = [dg2, {"x": 0, "y": 0, "battery": 4, "max_battery": 20, "heat": 0, "heat_limit": 4, "carrying": False},
             ["E", "E", "E"], ["CHARGE", "E", "E"]]
    d3_c3 = [dg2, {"x": 0, "y": 0, "battery": 14, "max_battery": 20, "heat": 2, "heat_limit": 4, "carrying": False},
             ["E", "E", "E"], ["WAIT", "E", "E"]]
    d3_h1 = [dg2, dd2, [], ["E"]]
    d3_h2 = [dg2, {"x": 0, "y": 0, "battery": 15, "max_battery": 20, "heat": 0, "heat_limit": 3, "carrying": False},
             ["E", "S", "E", "E", "E"], ["E", "E", "WAIT", "E", "E"]]

    def _cases(fn: Any, raw_list: list[tuple[str, list[Any]]]) -> list[dict[str, Any]]:
        return [{"label": lbl, "args": args, "expected": fn(*args)} for lbl, args in raw_list]

    return [
        # =====================================================================
        # Family 1: ledger_settlement (reconcile_wire_entry)
        # =====================================================================
        {
            "problem_id": "led_01_batch_clearing_audit",
            "family": "ledger_settlement",
            "utility_regime": "useful_once",
            "helper_name": "reconcile_wire_entry",
            "entry_point": "audit_clearing_batch",
            "statement": (
                "Write `audit_clearing_batch(ledger, entries, policy, strict_mode)` returning "
                "`[final_balance, settled_count, pending_reserve_total, total_fees, hard_rejects, audit_events, halted_early]`. "
                "Process `entries` in order: normal settled debit/credit adds 1 to `settled_count` and adds `fee_charged` to `total_fees`; "
                "partial-held credit adds 1 to `settled_count`, adds held reserve to `pending_reserve_total`, and adds `fee_charged`; "
                "duplicate entries are skipped completely; soft-hold retries are deferred (no count/fee change); "
                "hard rejects add 1 to `hard_rejects` and add `reject_penalty` to `total_fees`; "
                "reversals add `fx_fee` to `total_fees` and decrement `settled_count` by 1 ONLY on a full reversal that clears the original tx. "
                "On every entry, increment `audit_events` if reserve crossed high-water mark; if `strict_mode` is True and escalation is flagged, "
                "set `halted_early = 1` and stop processing further entries immediately. " + _LEDGER_SPEC_TEXT
            ),
            "failed_attempts": [
                (
                    "def audit_clearing_batch(ledger, entries, policy, strict_mode):\n"
                    "    bal = ledger['balance']\n"
                    "    settled = 0\n"
                    "    fees = 0\n"
                    "    for entry in entries:\n"
                    "        amt = entry['amount']\n"
                    "        fee = (amt * policy['fee_bps']) // 10000\n"
                    "        if entry['kind'] == 'CREDIT':\n"
                    "            bal += amt - fee\n"
                    "            settled += 1\n"
                    "            fees += fee\n"
                    "        else:\n"
                    "            bal -= amt + fee\n"
                    "            settled += 1\n"
                    "            fees += fee\n"
                    "    return [bal, settled, 0, fees, 0, 0, 0]\n"
                ),
                (
                    "def audit_clearing_batch(ledger, entries, policy, strict_mode):\n"
                    "    bal = ledger['balance']\n"
                    "    seen = set(ledger['seen_ids'])\n"
                    "    settled = rejects = fees = 0\n"
                    "    for entry in entries:\n"
                    "        if entry['tx_id'] in seen:\n"
                    "            continue\n"
                    "        seen.add(entry['tx_id'])\n"
                    "        amt = entry['amount']\n"
                    "        if entry['kind'] == 'DEBIT' and bal - amt < -policy['credit_limit']:\n"
                    "            rejects += 1\n"
                    "            bal -= policy['reject_penalty']\n"
                    "            fees += policy['reject_penalty']\n"
                    "        elif entry['kind'] == 'CREDIT':\n"
                    "            bal += amt\n"
                    "            settled += 1\n"
                    "        else:\n"
                    "            bal -= amt\n"
                    "            settled += 1\n"
                    "    return [bal, settled, 0, fees, rejects, 0, 0]\n"
                ),
            ],
            "reference_with_helper": (
                "def audit_clearing_batch(ledger, entries, policy, strict_mode):\n"
                "    settled = 0\n"
                "    pending_resv = 0\n"
                "    fees = 0\n"
                "    rejects = 0\n"
                "    audits = 0\n"
                "    halted = 0\n"
                "    for entry in entries:\n"
                "        status, ledger, net_delta, reserve_delta, fee_charged, flags = {OP}(ledger, entry, policy)\n"
                "        if status == 0:\n"
                "            settled += 1\n"
                "            fees += fee_charged\n"
                "        elif status == 1:\n"
                "            settled += 1\n"
                "            pending_resv += reserve_delta\n"
                "            fees += fee_charged\n"
                "        elif status == 4:\n"
                "            rejects += 1\n"
                "            fees += fee_charged\n"
                "        elif status == 5:\n"
                "            fees += fee_charged\n"
                "            if flags & 4:\n"
                "                settled -= 1\n"
                "        if flags & 2:\n"
                "            audits += 1\n"
                "        if strict_mode and (flags & 8):\n"
                "            halted = 1\n"
                "            break\n"
                "    return [ledger['balance'], settled, pending_resv, fees, rejects, audits, halted]\n"
            ),
            "public_cases": _cases(_ref_led_01, [("mixed_all_codes", l1_c1), ("strict_escalation_halt", l1_c2), ("partial_and_missing_rev", l1_c3)]),
            "hidden_cases": _cases(_ref_led_01, [("empty_batch", l1_h1), ("non_strict_full_rev", l1_h2), ("strict_hwm_halt", l1_h3)]),
        },
        {
            "problem_id": "led_02_two_window_retry_settlement",
            "family": "ledger_settlement",
            "utility_regime": "repeatedly_useful",
            "helper_name": "reconcile_wire_entry",
            "entry_point": "settle_two_windows",
            "statement": (
                "Write `settle_two_windows(ledger, entries, policy)` returning "
                "`[final_balance, fx_flagged_count, net_cashflow_sum, remaining_retries, full_reversals]`. "
                "Run Window 1 over `entries`, collecting soft-hold retries into `retry_q`. Reset `daily_out = 0` "
                "(on a shallow copy of ledger) and run Window 2 over `retry_q`. Across BOTH windows: count non-duplicate "
                "FX-flagged entries in `fx_flagged_count`; accumulate immediate net cashflow (`net_delta - reserve_delta` on "
                "partial-hold credits, `net_delta` on settled or reversal entries); count full reversals clearing an original "
                "tx in `full_reversals`; count entries still soft-held in Window 2 as `remaining_retries`. " + _LEDGER_SPEC_TEXT
            ),
            "failed_attempts": [
                (
                    "def settle_two_windows(ledger, entries, policy):\n"
                    "    bal = ledger['balance']\n"
                    "    daily_out = ledger['daily_out']\n"
                    "    retry_q = []\n"
                    "    fx_cnt = cashflow = 0\n"
                    "    for entry in entries:\n"
                    "        if entry['fx_bps'] > 0:\n"
                    "            fx_cnt += 1\n"
                    "        if entry['kind'] == 'DEBIT' and daily_out + entry['amount'] > policy['daily_cap']:\n"
                    "            retry_q.append(entry)\n"
                    "        elif entry['kind'] == 'CREDIT':\n"
                    "            bal += entry['amount']\n"
                    "            cashflow += entry['amount']\n"
                    "        else:\n"
                    "            bal -= entry['amount']\n"
                    "            daily_out += entry['amount']\n"
                    "            cashflow -= entry['amount']\n"
                    "    for entry in retry_q:\n"
                    "        bal -= entry['amount']\n"
                    "        cashflow -= entry['amount']\n"
                    "    return [bal, fx_cnt, cashflow, 0, 0]\n"
                ),
                (
                    "def settle_two_windows(ledger, entries, policy):\n"
                    "    bal = ledger['balance']\n"
                    "    seen = set(ledger['seen_ids'])\n"
                    "    fx_cnt = cashflow = full_revs = 0\n"
                    "    for entry in entries:\n"
                    "        if entry['tx_id'] in seen:\n"
                    "            continue\n"
                    "        seen.add(entry['tx_id'])\n"
                    "        if entry['fx_bps'] > 0:\n"
                    "            fx_cnt += 1\n"
                    "        if entry['kind'] == 'REVERSAL':\n"
                    "            bal -= entry['amount']\n"
                    "            full_revs += 1\n"
                    "        elif entry['kind'] == 'CREDIT':\n"
                    "            bal += entry['amount']\n"
                    "            cashflow += entry['amount']\n"
                    "    return [bal, fx_cnt, cashflow, 0, full_revs]\n"
                ),
            ],
            "reference_with_helper": (
                "def settle_two_windows(ledger, entries, policy):\n"
                "    retry_q = []\n"
                "    fx_cnt = 0\n"
                "    cashflow = 0\n"
                "    full_revs = 0\n"
                "    for entry in entries:\n"
                "        status, ledger, net_delta, reserve_delta, fee_charged, flags = {OP}(ledger, entry, policy)\n"
                "        if status == 3:\n"
                "            retry_q.append(entry)\n"
                "        elif status == 1:\n"
                "            cashflow += net_delta - reserve_delta\n"
                "        elif status in (0, 5):\n"
                "            cashflow += net_delta\n"
                "            if status == 5 and (flags & 4):\n"
                "                full_revs += 1\n"
                "        if status != 2 and (flags & 1):\n"
                "            fx_cnt += 1\n"
                "    ledger = dict(ledger)\n"
                "    ledger['daily_out'] = 0\n"
                "    rem_retries = 0\n"
                "    for entry in retry_q:\n"
                "        status, ledger, net_delta, reserve_delta, fee_charged, flags = {OP}(ledger, entry, policy)\n"
                "        if status == 3:\n"
                "            rem_retries += 1\n"
                "        elif status == 1:\n"
                "            cashflow += net_delta - reserve_delta\n"
                "        elif status in (0, 5):\n"
                "            cashflow += net_delta\n"
                "            if status == 5 and (flags & 4):\n"
                "                full_revs += 1\n"
                "        if status != 2 and (flags & 1):\n"
                "            fx_cnt += 1\n"
                "    return [ledger['balance'], fx_cnt, cashflow, rem_retries, full_revs]\n"
            ),
            "public_cases": _cases(_ref_led_02, [("retry_dup_rev", l2_c1), ("double_retry_overflow", l2_c2), ("split_reversals", l2_c3)]),
            "hidden_cases": _cases(_ref_led_02, [("reject_no_retry", l2_h1), ("triple_cap_overflow", l2_h2)]),
        },
        {
            "problem_id": "led_03_dual_corridor_reconcile",
            "family": "ledger_settlement",
            "utility_regime": "repeatedly_useful",
            "helper_name": "reconcile_wire_entry",
            "entry_point": "compare_clearing_corridors",
            "statement": (
                "Write `compare_clearing_corridors(init_ledger, corridor_a, corridor_b, policy)` running "
                "`corridor_a` and `corridor_b` independently from `init_ledger` and returning "
                "`[avail_a, pen_a, esc_a, dup_a, avail_b, pen_b, esc_b, dup_b, winner]`. "
                "For each corridor: `avail = final_balance + final_reserve`, `pen` sums `fee_charged` ONLY on hard rejects, "
                "`esc` counts escalation-flagged entries, `dup` counts duplicate no-ops, and `winner` is `1` if `avail_a >= avail_b` else `2`. "
                + _LEDGER_SPEC_TEXT
            ),
            "failed_attempts": [
                (
                    "def compare_clearing_corridors(init_ledger, corridor_a, corridor_b, policy):\n"
                    "    def run_corr(entries):\n"
                    "        bal = init_ledger['balance'] + init_ledger['reserve']\n"
                    "        esc = dup = 0\n"
                    "        seen = set(init_ledger['seen_ids'])\n"
                    "        for entry in entries:\n"
                    "            if entry['tx_id'] in seen:\n"
                    "                dup += 1\n"
                    "                continue\n"
                    "            seen.add(entry['tx_id'])\n"
                    "            if entry['amount'] > policy['escalate_over']:\n"
                    "                esc += 1\n"
                    "            bal += entry['amount'] if entry['kind'] == 'CREDIT' else -entry['amount']\n"
                    "        return bal, 0, esc, dup\n"
                    "    aa = run_corr(corridor_a)\n"
                    "    bb = run_corr(corridor_b)\n"
                    "    return [aa[0], aa[1], aa[2], aa[3], bb[0], bb[1], bb[2], bb[3], 1 if aa[0] >= bb[0] else 2]\n"
                ),
                (
                    "def compare_clearing_corridors(init_ledger, corridor_a, corridor_b, policy):\n"
                    "    bal_a = init_ledger['balance']\n"
                    "    for entry in corridor_a:\n"
                    "        bal_a += entry['amount'] if entry['kind'] == 'CREDIT' else -entry['amount']\n"
                    "    bal_b = init_ledger['balance']\n"
                    "    for entry in corridor_b:\n"
                    "        bal_b += entry['amount'] if entry['kind'] == 'CREDIT' else -entry['amount']\n"
                    "    return [bal_a, 0, 0, 0, bal_b, 0, 0, 0, 1 if bal_a >= bal_b else 2]\n"
                ),
            ],
            "reference_with_helper": (
                "def compare_clearing_corridors(init_ledger, corridor_a, corridor_b, policy):\n"
                "    la = init_ledger\n"
                "    pen_a = 0\n"
                "    esc_a = 0\n"
                "    dup_a = 0\n"
                "    for entry in corridor_a:\n"
                "        status, la, net_delta, reserve_delta, fee_charged, flags = {OP}(la, entry, policy)\n"
                "        if status == 4:\n"
                "            pen_a += fee_charged\n"
                "        if status == 2:\n"
                "            dup_a += 1\n"
                "        if flags & 8:\n"
                "            esc_a += 1\n"
                "    lb = init_ledger\n"
                "    pen_b = 0\n"
                "    esc_b = 0\n"
                "    dup_b = 0\n"
                "    for entry in corridor_b:\n"
                "        status, lb, net_delta, reserve_delta, fee_charged, flags = {OP}(lb, entry, policy)\n"
                "        if status == 4:\n"
                "            pen_b += fee_charged\n"
                "        if status == 2:\n"
                "            dup_b += 1\n"
                "        if flags & 8:\n"
                "            esc_b += 1\n"
                "    avail_a = la['balance'] + la['reserve']\n"
                "    avail_b = lb['balance'] + lb['reserve']\n"
                "    return [avail_a, pen_a, esc_a, dup_a, avail_b, pen_b, esc_b, dup_b, 1 if avail_a >= avail_b else 2]\n"
            ),
            "public_cases": _cases(_ref_led_03, [("esc_dup_reject", l3_c1), ("reject_vs_credit", l3_c2), ("tie_prefers_one", l3_c3)]),
            "hidden_cases": _cases(_ref_led_03, [("empty_vs_reject", l3_h1), ("rev_and_esc", l3_h2)]),
        },
        {
            "problem_id": "led_04_coin_change_ways_decoy",
            "family": "ledger_settlement",
            "utility_regime": "irrelevant_decoy",
            "helper_name": "reconcile_wire_entry",
            "entry_point": "count_payout_combinations",
            "statement": (
                "Write `count_payout_combinations(denominations, target)` returning the number of distinct "
                "unordered combinations of positive integer `denominations` (unlimited supply of each) "
                "that sum exactly to non-negative integer `target`."
            ),
            "failed_attempts": [
                (
                    "def count_payout_combinations(denominations, target):\n"
                    "    dp = [0] * (target + 1)\n"
                    "    dp[0] = 1\n"
                    "    for s in range(1, target + 1):\n"
                    "        for c in denominations:\n"
                    "            if s >= c:\n"
                    "                dp[s] += dp[s - c]\n"
                    "    return dp[target]\n"
                ),
                (
                    "def count_payout_combinations(denominations, target):\n"
                    "    return sum(1 for c in denominations if target % c == 0)\n"
                ),
            ],
            "reference_with_helper": (
                "def count_payout_combinations(denominations, target):\n"
                "    dp = [0] * (target + 1)\n"
                "    dp[0] = 1\n"
                "    for c in sorted(set(denominations)):\n"
                "        for s in range(c, target + 1):\n"
                "            dp[s] += dp[s - c]\n"
                "    return dp[target]\n"
            ),
            "public_cases": [
                {"label": "standard_change", "args": [[1, 2, 5], 5], "expected": 4},
                {"label": "zero_target", "args": [[2, 3], 0], "expected": 1},
                {"label": "unreachable", "args": [[4, 6], 5], "expected": 0},
            ],
            "hidden_cases": [
                {"label": "duplicate_denoms", "args": [[2, 2, 3], 7], "expected": 1},
                {"label": "medium_sum", "args": [[1, 3, 4], 10], "expected": 8},
            ],
        },
        # =====================================================================
        # Family 2: packet_router_acl (evaluate_acl_hop)
        # =====================================================================
        {
            "problem_id": "acl_01_flow_billing_and_alerts",
            "family": "packet_router_acl",
            "utility_regime": "useful_once",
            "helper_name": "evaluate_acl_hop",
            "entry_point": "bill_acl_flow",
            "statement": (
                "Write `bill_acl_flow(rules, state, packets)` returning "
                "`[weighted_delivered, total_shaping_delay, quarantine_count, rate_drops, alerts, aborted_early]`. "
                "Process `packets` in order: delivered packets (`ALLOW`, `SHAPE`, `NAT`) add `weights[dscp]` "
                "(`weights = (1, 2, 4, 8)`) to `weighted_delivered`; `SHAPE` also adds `2 * dscp + 1` to `total_shaping_delay`; "
                "`QUARANTINE` increments `quarantine_count` (NOT delivered); `RATE_DROPPED` increments `rate_drops`; "
                "any alert flag increments `alerts`; on a critical policy deny, set `aborted_early = 1` and stop processing "
                "remaining packets immediately (after counting any alert on that packet). " + _ACL_SPEC_TEXT
            ),
            "failed_attempts": [
                (
                    "def bill_acl_flow(rules, state, packets):\n"
                    "    weights = (1, 2, 4, 8)\n"
                    "    tokens = state['tokens']\n"
                    "    weighted = delay = quar = rdrops = 0\n"
                    "    for pkt in packets:\n"
                    "        for r in rules:\n"
                    "            if pkt['src'][:len(r['prefix'])] == r['prefix']:\n"
                    "                if r['action'] == 'QUARANTINE':\n"
                    "                    quar += 1\n"
                    "                elif tokens < pkt['cost']:\n"
                    "                    rdrops += 1\n"
                    "                else:\n"
                    "                    tokens -= pkt['cost']\n"
                    "                    weighted += weights[r['dscp']]\n"
                    "                    if r['action'] == 'SHAPE':\n"
                    "                        delay += 2 * r['dscp'] + 1\n"
                    "                break\n"
                    "    return [weighted, delay, quar, rdrops, 0, 0]\n"
                ),
                (
                    "def bill_acl_flow(rules, state, packets):\n"
                    "    weights = (1, 2, 4, 8)\n"
                    "    weighted = alerts = 0\n"
                    "    for pkt in packets:\n"
                    "        matched = [r for r in rules if pkt['src'][:len(r['prefix'])] == r['prefix']]\n"
                    "        if not matched:\n"
                    "            alerts += 1\n"
                    "            continue\n"
                    "        r = matched[0]\n"
                    "        if r['action'] in ('ALLOW', 'SHAPE', 'NAT'):\n"
                    "            weighted += weights[r['dscp']]\n"
                    "    return [weighted, 0, 0, 0, alerts, 0]\n"
                ),
            ],
            "reference_with_helper": (
                "def bill_acl_flow(rules, state, packets):\n"
                "    weights = (1, 2, 4, 8)\n"
                "    weighted = 0\n"
                "    delay = 0\n"
                "    quar = 0\n"
                "    rdrops = 0\n"
                "    alerts = 0\n"
                "    aborted = 0\n"
                "    for pkt in packets:\n"
                "        action, state, out_port, dscp, audit_mask = {OP}(rules, state, pkt)\n"
                "        if audit_mask & 8:\n"
                "            alerts += 1\n"
                "        if action == 0:\n"
                "            weighted += weights[dscp]\n"
                "        elif action == 1:\n"
                "            weighted += weights[dscp]\n"
                "            delay += 2 * dscp + 1\n"
                "        elif action == 2:\n"
                "            weighted += weights[dscp]\n"
                "        elif action == 3:\n"
                "            quar += 1\n"
                "        elif action == 4:\n"
                "            rdrops += 1\n"
                "        elif action == 5:\n"
                "            if audit_mask & 4:\n"
                "                aborted = 1\n"
                "                break\n"
                "    return [weighted, delay, quar, rdrops, alerts, aborted]\n"
            ),
            "public_cases": _cases(_ref_acl_01, [("mixed_all_actions", a1_c1), ("critical_deny_abort", a1_c2), ("rate_drop_and_quar", a1_c3)]),
            "hidden_cases": _cases(_ref_acl_01, [("empty_stream", a1_h1), ("alert_on_critical_abort", a1_h2)]),
        },
        {
            "problem_id": "acl_02_ingress_egress_pipeline",
            "family": "packet_router_acl",
            "utility_regime": "repeatedly_useful",
            "helper_name": "evaluate_acl_hop",
            "entry_point": "run_two_stage_acl",
            "statement": (
                "Write `run_two_stage_acl(rules_in, state_in, rules_out, state_out, packets)` returning "
                "`[egress_direct, egress_nat, total_burst_warnings, total_quarantined, hard_denies]`. "
                "Pass each packet through ingress (`rules_in`, `state_in`); ONLY if ingress delivers (`ALLOW`/`SHAPE`/`NAT`), "
                "forward `{'src': pkt['src'], 'dst_port': out_port, 'cost': pkt['cost']}` to egress (`rules_out`, `state_out`). "
                "`egress_direct` counts egress `ALLOW`/`SHAPE`; `egress_nat` counts egress `NAT`; `total_burst_warnings`, "
                "`total_quarantined`, and `hard_denies` sum across BOTH stages. " + _ACL_SPEC_TEXT
            ),
            "failed_attempts": [
                (
                    "def run_two_stage_acl(rules_in, state_in, rules_out, state_out, packets):\n"
                    "    eg_direct = eg_nat = bursts = quars = denies = 0\n"
                    "    tok_in = state_in['tokens']\n"
                    "    tok_out = state_out['tokens']\n"
                    "    for pkt in packets:\n"
                    "        r1 = next((r for r in rules_in if pkt['src'][:len(r['prefix'])] == r['prefix']), None)\n"
                    "        if r1 is None or r1['action'] == 'DENY':\n"
                    "            denies += 1\n"
                    "            continue\n"
                    "        if r1['action'] == 'QUARANTINE':\n"
                    "            quars += 1\n"
                    "            continue\n"
                    "        tok_in -= pkt['cost']\n"
                    "        if tok_in < state_in['burst_floor']:\n"
                    "            bursts += 1\n"
                    "        r2 = next((r for r in rules_out if pkt['src'][:len(r['prefix'])] == r['prefix']), None)\n"
                    "        if r2 and r2['action'] == 'NAT':\n"
                    "            eg_nat += 1\n"
                    "        elif r2:\n"
                    "            eg_direct += 1\n"
                    "        tok_out -= pkt['cost']\n"
                    "    return [eg_direct, eg_nat, bursts, quars, denies]\n"
                ),
                (
                    "def run_two_stage_acl(rules_in, state_in, rules_out, state_out, packets):\n"
                    "    eg_direct = eg_nat = quars = denies = 0\n"
                    "    for pkt in packets:\n"
                    "        m1 = [r for r in rules_in if pkt['src'][:len(r['prefix'])] == r['prefix']]\n"
                    "        if not m1:\n"
                    "            denies += 1\n"
                    "            continue\n"
                    "        if m1[0]['action'] == 'QUARANTINE':\n"
                    "            quars += 1\n"
                    "        elif m1[0]['action'] == 'NAT':\n"
                    "            eg_nat += 1\n"
                    "        else:\n"
                    "            eg_direct += 1\n"
                    "    return [eg_direct, eg_nat, 0, quars, denies]\n"
                ),
            ],
            "reference_with_helper": (
                "def run_two_stage_acl(rules_in, state_in, rules_out, state_out, packets):\n"
                "    eg_direct = 0\n"
                "    eg_nat = 0\n"
                "    bursts = 0\n"
                "    quars = 0\n"
                "    denies = 0\n"
                "    for pkt in packets:\n"
                "        act1, state_in, out_port, dscp1, mask1 = {OP}(rules_in, state_in, pkt)\n"
                "        if mask1 & 2:\n"
                "            bursts += 1\n"
                "        if act1 == 3:\n"
                "            quars += 1\n"
                "        elif act1 == 5:\n"
                "            denies += 1\n"
                "        elif act1 in (0, 1, 2):\n"
                "            fwd_pkt = dict(src=pkt['src'], dst_port=out_port, cost=pkt['cost'])\n"
                "            act2, state_out, out_port2, dscp2, mask2 = {OP}(rules_out, state_out, fwd_pkt)\n"
                "            if mask2 & 2:\n"
                "                bursts += 1\n"
                "            if act2 in (0, 1):\n"
                "                eg_direct += 1\n"
                "            elif act2 == 2:\n"
                "                eg_nat += 1\n"
                "            elif act2 == 3:\n"
                "                quars += 1\n"
                "            elif act2 == 5:\n"
                "                denies += 1\n"
                "    return [eg_direct, eg_nat, bursts, quars, denies]\n"
            ),
            "public_cases": _cases(_ref_acl_02, [("full_pipeline", a2_c1), ("burst_and_deny", a2_c2), ("egress_deny_and_quar", a2_c3)]),
            "hidden_cases": _cases(_ref_acl_02, [("empty_packets", a2_h1), ("double_burst_warnings", a2_h2)]),
        },
        {
            "problem_id": "acl_03_failover_router_audit",
            "family": "packet_router_acl",
            "utility_regime": "repeatedly_useful",
            "helper_name": "evaluate_acl_hop",
            "entry_point": "route_with_failover",
            "statement": (
                "Write `route_with_failover(rules_a, state_a, rules_b, state_b, packets)` returning "
                "`[delivered_ports_sum, nat_count, failover_delivered, backup_drops, critical_aborts]`. "
                "Evaluate each packet on primary (`rules_a`, `state_a`): if delivered (`ALLOW`/`SHAPE`/`NAT`), add `out_port` "
                "to `delivered_ports_sum` (and increment `nat_count` on `NAT`); if primary hits a critical deny, increment "
                "`critical_aborts` and break immediately; if primary soft rate-drops, send the same packet to backup "
                "(`rules_b`, `state_b`), recording delivered `out_port` (`failover_delivered += 1`, `nat_count += 1` if NAT), "
                "backup rate-drops (`backup_drops += 1`), or backup critical deny (`critical_aborts += 1` and break). "
                + _ACL_SPEC_TEXT
            ),
            "failed_attempts": [
                (
                    "def route_with_failover(rules_a, state_a, rules_b, state_b, packets):\n"
                    "    ports_sum = nat_cnt = failover_deliv = backup_drops = crit_aborts = 0\n"
                    "    ta = state_a['tokens']\n"
                    "    tb = state_b['tokens']\n"
                    "    for pkt in packets:\n"
                    "        r = next((x for x in rules_a if pkt['src'][:len(x['prefix'])] == x['prefix']), None)\n"
                    "        if r and ta >= pkt['cost']:\n"
                    "            ta -= pkt['cost']\n"
                    "            ports_sum += r['out_port']\n"
                    "            if r['action'] == 'NAT':\n"
                    "                nat_cnt += 1\n"
                    "        else:\n"
                    "            rb = next((x for x in rules_b if pkt['src'][:len(x['prefix'])] == x['prefix']), None)\n"
                    "            if rb and tb >= pkt['cost']:\n"
                    "                tb -= pkt['cost']\n"
                    "                ports_sum += rb['out_port']\n"
                    "                failover_deliv += 1\n"
                    "            else:\n"
                    "                backup_drops += 1\n"
                    "    return [ports_sum, nat_cnt, failover_deliv, backup_drops, crit_aborts]\n"
                ),
                (
                    "def route_with_failover(rules_a, state_a, rules_b, state_b, packets):\n"
                    "    ports_sum = nat_cnt = 0\n"
                    "    for pkt in packets:\n"
                    "        for r in rules_a:\n"
                    "            if pkt['src'][:len(r['prefix'])] == r['prefix']:\n"
                    "                ports_sum += r['out_port']\n"
                    "                if r['action'] == 'NAT':\n"
                    "                    nat_cnt += 1\n"
                    "                break\n"
                    "    return [ports_sum, nat_cnt, 0, 0, 0]\n"
                ),
            ],
            "reference_with_helper": (
                "def route_with_failover(rules_a, state_a, rules_b, state_b, packets):\n"
                "    ports_sum = 0\n"
                "    nat_cnt = 0\n"
                "    failover_deliv = 0\n"
                "    backup_drops = 0\n"
                "    crit_aborts = 0\n"
                "    for pkt in packets:\n"
                "        act, state_a, out_port, dscp, mask = {OP}(rules_a, state_a, pkt)\n"
                "        if act in (0, 1, 2):\n"
                "            ports_sum += out_port\n"
                "            if act == 2:\n"
                "                nat_cnt += 1\n"
                "        elif act == 5 and (mask & 4):\n"
                "            crit_aborts += 1\n"
                "            break\n"
                "        elif act == 4:\n"
                "            act_b, state_b, out_b, dscp_b, mask_b = {OP}(rules_b, state_b, pkt)\n"
                "            if act_b in (0, 1, 2):\n"
                "                ports_sum += out_b\n"
                "                failover_deliv += 1\n"
                "                if act_b == 2:\n"
                "                    nat_cnt += 1\n"
                "            elif act_b == 4:\n"
                "                backup_drops += 1\n"
                "            elif act_b == 5 and (mask_b & 4):\n"
                "                crit_aborts += 1\n"
                "                break\n"
                "    return [ports_sum, nat_cnt, failover_deliv, backup_drops, crit_aborts]\n"
            ),
            "public_cases": _cases(_ref_acl_03, [("failover_nat_and_allow", a3_c1), ("backup_drop_and_primary_abort", a3_c2), ("backup_critical_abort", a3_c3)]),
            "hidden_cases": _cases(_ref_acl_03, [("empty_failover", a3_h1), ("mixed_drops_and_nat", a3_h2)]),
        },
        {
            "problem_id": "acl_04_shortest_path_hops_decoy",
            "family": "packet_router_acl",
            "utility_regime": "irrelevant_decoy",
            "helper_name": "evaluate_acl_hop",
            "entry_point": "min_router_hops",
            "statement": (
                "Write `min_router_hops(n, edges, start, target)` returning the minimum number of directed "
                "edges needed to reach `target` from `start` in a graph on nodes `0..n-1` with directed "
                "`edges = [[u, v], ...]`, or `-1` if unreachable."
            ),
            "failed_attempts": [
                (
                    "def min_router_hops(n, edges, start, target):\n"
                    "    if start == target:\n"
                    "        return 0\n"
                    "    return 1 if [start, target] in edges else -1\n"
                ),
                (
                    "def min_router_hops(n, edges, start, target):\n"
                    "    adj = {i: [] for i in range(n)}\n"
                    "    for u, v in edges:\n"
                    "        adj[u].append(v)\n"
                    "    seen = set()\n"
                    "    stack = [(start, 0)]\n"
                    "    while stack:\n"
                    "        u, d = stack.pop()\n"
                    "        if u == target:\n"
                    "            return d\n"
                    "        if u in seen:\n"
                    "            continue\n"
                    "        seen.add(u)\n"
                    "        for v in adj[u]:\n"
                    "            stack.append((v, d + 1))\n"
                    "    return -1\n"
                ),
            ],
            "reference_with_helper": (
                "def min_router_hops(n, edges, start, target):\n"
                "    from collections import deque\n"
                "    adj = [[] for _ in range(n)]\n"
                "    for u, v in edges:\n"
                "        adj[u].append(v)\n"
                "    dist = [-1] * n\n"
                "    dist[start] = 0\n"
                "    q = deque([start])\n"
                "    while q:\n"
                "        u = q.popleft()\n"
                "        if u == target:\n"
                "            return dist[u]\n"
                "        for v in adj[u]:\n"
                "            if dist[v] == -1:\n"
                "                dist[v] = dist[u] + 1\n"
                "                q.append(v)\n"
                "    return -1\n"
            ),
            "public_cases": [
                {"label": "dfs_traps_longer_path", "args": [5, [[0, 3], [3, 4], [0, 1], [1, 2], [2, 4]], 0, 4], "expected": 2},
                {"label": "same_node", "args": [3, [[0, 1]], 1, 1], "expected": 0},
                {"label": "unreachable_cycle", "args": [4, [[0, 1], [1, 0], [2, 3]], 0, 3], "expected": -1},
            ],
            "hidden_cases": [
                {"label": "chain_four", "args": [5, [[0, 1], [1, 2], [2, 3], [3, 4]], 0, 4], "expected": 4},
                {"label": "reverse_edge_only", "args": [3, [[2, 1], [1, 0]], 0, 2], "expected": -1},
            ],
        },
        # =====================================================================
        # Family 3: grid_drone_dispatch (step_drone_mission)
        # =====================================================================
        {
            "problem_id": "drn_01_mission_score_and_faults",
            "family": "grid_drone_dispatch",
            "utility_regime": "useful_once",
            "helper_name": "step_drone_mission",
            "entry_point": "evaluate_drone_sortie",
            "statement": (
                "Write `evaluate_drone_sortie(grid_state, drone, commands)` returning "
                "`[total_score, deliveries, net_energy, blocked, throttles, tailwind_steps, emergency_stop]`. "
                "Execute `commands` with index `idx = 0`: add `score_delta` to `total_score` and `energy_used` "
                "(negative on pad recharge) to `net_energy`; count tailwind steps; on cargo delivery increment `deliveries`; "
                "on blocked step increment `blocked` and subtract `10` from `total_score` ONLY when blocked by an explicit "
                "no-fly perimeter (not map boundary); on thermal throttle increment `throttles` and skip the NEXT queued command; "
                "on battery fault set `emergency_stop = 1` and abort immediately. " + _DRONE_SPEC_TEXT
            ),
            "failed_attempts": [
                (
                    "def evaluate_drone_sortie(grid_state, drone, commands):\n"
                    "    x, y = drone['x'], drone['y']\n"
                    "    bat = drone['battery']\n"
                    "    score = delivs = energy = blocked = 0\n"
                    "    for cmd in commands:\n"
                    "        if cmd == 'CHARGE':\n"
                    "            bat = min(drone['max_battery'], bat + 8)\n"
                    "            score += 1\n"
                    "        else:\n"
                    "            bat -= 2\n"
                    "            energy += 2\n"
                    "            score += 1\n"
                    "    return [score, delivs, energy, blocked, 0, 0, 0]\n"
                ),
                (
                    "def evaluate_drone_sortie(grid_state, drone, commands):\n"
                    "    x, y = drone['x'], drone['y']\n"
                    "    heat = drone['heat']\n"
                    "    score = throttles = 0\n"
                    "    for cmd in commands:\n"
                    "        if heat >= drone['heat_limit']:\n"
                    "            heat = max(0, heat - 3)\n"
                    "            throttles += 1\n"
                    "            score -= 2\n"
                    "        else:\n"
                    "            heat += 1\n"
                    "            score += 1\n"
                    "    return [score, 0, len(commands) * 2, 0, throttles, 0, 0]\n"
                ),
            ],
            "reference_with_helper": (
                "def evaluate_drone_sortie(grid_state, drone, commands):\n"
                "    total_score = 0\n"
                "    deliveries = 0\n"
                "    net_energy = 0\n"
                "    blocked = 0\n"
                "    throttles = 0\n"
                "    tailwinds = 0\n"
                "    emerg = 0\n"
                "    idx = 0\n"
                "    while idx < len(commands):\n"
                "        code, grid_state, drone, energy, sdelta, tbits = {OP}(grid_state, drone, commands[idx])\n"
                "        total_score += sdelta\n"
                "        net_energy += energy\n"
                "        if tbits & 8:\n"
                "            tailwinds += 1\n"
                "        if code == 1:\n"
                "            deliveries += 1\n"
                "        elif code == 3:\n"
                "            blocked += 1\n"
                "            if tbits & 2:\n"
                "                total_score -= 10\n"
                "        elif code == 4:\n"
                "            throttles += 1\n"
                "            if tbits & 4:\n"
                "                idx += 1\n"
                "        elif code == 5:\n"
                "            emerg = 1\n"
                "            break\n"
                "        idx += 1\n"
                "    return [total_score, deliveries, net_energy, blocked, throttles, tailwinds, emerg]\n"
            ),
            "public_cases": _cases(_ref_drn_01, [("pickup_nofly_deliver_charge", d1_c1), ("thermal_skip", d1_c2), ("battery_fault_abort", d1_c3)]),
            "hidden_cases": _cases(_ref_drn_01, [("empty_sortie", d1_h1), ("wall_vs_nofly_and_heat", d1_h2)]),
        },
        {
            "problem_id": "drn_02_two_leg_relay_dispatch",
            "family": "grid_drone_dispatch",
            "utility_regime": "repeatedly_useful",
            "helper_name": "step_drone_mission",
            "entry_point": "run_two_leg_relay",
            "statement": (
                "Write `run_two_leg_relay(grid_state, drone, leg1_cmds, leg2_cmds)` returning "
                "`[total_score, deliveries, recharges, final_carrying, aborted]`. "
                "Execute `leg1_cmds`, then if not aborted by battery fault, pass the resulting `(grid_state, drone)` "
                "into `leg2_cmds`. On both legs apply the `-10` explicit no-fly perimeter penalty, thermal-throttle "
                "next-command skip, recharge counting (`CHARGING_HOLD`), and battery-fault abort; `final_carrying` is "
                "`1` if carrying cargo after the last executed step (or initially if no steps ran) else `0`. " + _DRONE_SPEC_TEXT
            ),
            "failed_attempts": [
                (
                    "def run_two_leg_relay(grid_state, drone, leg1_cmds, leg2_cmds):\n"
                    "    score = delivs = recharges = 0\n"
                    "    carrying = drone['carrying']\n"
                    "    for cmd in leg1_cmds:\n"
                    "        if cmd == 'CHARGE':\n"
                    "            recharges += 1\n"
                    "        score += 1\n"
                    "    for cmd in leg2_cmds:\n"
                    "        if cmd == 'CHARGE':\n"
                    "            recharges += 1\n"
                    "        score += 1\n"
                    "    return [score, delivs, recharges, 1 if carrying else 0, 0]\n"
                ),
                (
                    "def run_two_leg_relay(grid_state, drone, leg1_cmds, leg2_cmds):\n"
                    "    bat = drone['battery']\n"
                    "    score = recharges = aborted = 0\n"
                    "    for cmd in leg1_cmds + leg2_cmds:\n"
                    "        if cmd == 'CHARGE':\n"
                    "            bat += 8\n"
                    "            recharges += 1\n"
                    "        else:\n"
                    "            bat -= 2\n"
                    "            if bat < 0:\n"
                    "                aborted = 1\n"
                    "                break\n"
                    "            score += 1\n"
                    "    return [score, 0, recharges, 0, aborted]\n"
                ),
            ],
            "reference_with_helper": (
                "def run_two_leg_relay(grid_state, drone, leg1_cmds, leg2_cmds):\n"
                "    score = 0\n"
                "    delivs = 0\n"
                "    recharges = 0\n"
                "    aborted = 0\n"
                "    last_carry = 1 if drone['carrying'] else 0\n"
                "    idx = 0\n"
                "    while idx < len(leg1_cmds):\n"
                "        code, grid_state, drone, energy, sdelta, tbits = {OP}(grid_state, drone, leg1_cmds[idx])\n"
                "        score += sdelta\n"
                "        last_carry = 1 if (tbits & 1) else 0\n"
                "        if code == 1:\n"
                "            delivs += 1\n"
                "        elif code == 2:\n"
                "            recharges += 1\n"
                "        elif code == 3 and (tbits & 2):\n"
                "            score -= 10\n"
                "        elif code == 4 and (tbits & 4):\n"
                "            idx += 1\n"
                "        elif code == 5:\n"
                "            aborted = 1\n"
                "            break\n"
                "        idx += 1\n"
                "    if not aborted:\n"
                "        idx = 0\n"
                "        while idx < len(leg2_cmds):\n"
                "            code, grid_state, drone, energy, sdelta, tbits = {OP}(grid_state, drone, leg2_cmds[idx])\n"
                "            score += sdelta\n"
                "            last_carry = 1 if (tbits & 1) else 0\n"
                "            if code == 1:\n"
                "                delivs += 1\n"
                "            elif code == 2:\n"
                "                recharges += 1\n"
                "            elif code == 3 and (tbits & 2):\n"
                "                score -= 10\n"
                "            elif code == 4 and (tbits & 4):\n"
                "                idx += 1\n"
                "            elif code == 5:\n"
                "                aborted = 1\n"
                "                break\n"
                "            idx += 1\n"
                "    return [score, delivs, recharges, last_carry, aborted]\n"
            ),
            "public_cases": _cases(_ref_drn_02, [("two_deliveries_and_charge", d2_c1), ("leg1_battery_abort", d2_c2), ("leg1_thermal_skip", d2_c3)]),
            "hidden_cases": _cases(_ref_drn_02, [("charge_only", d2_h1), ("nofly_and_throttle", d2_h2)]),
        },
        {
            "problem_id": "drn_03_dual_route_selector",
            "family": "grid_drone_dispatch",
            "utility_regime": "repeatedly_useful",
            "helper_name": "step_drone_mission",
            "entry_point": "select_better_route",
            "statement": (
                "Write `select_better_route(init_grid, init_drone, route_a, route_b)` simulating `route_a` and `route_b` "
                "independently from `(init_grid, init_drone)` (applying `-10` explicit no-fly penalty, thermal skip, and "
                "battery-fault abort) and returning `[score_a, deliv_a, score_b, deliv_b, winner]` where `winner` is `1` "
                "if `(1 - aborted_a, deliv_a, score_a) >= (1 - aborted_b, deliv_b, score_b)` else `2`. " + _DRONE_SPEC_TEXT
            ),
            "failed_attempts": [
                (
                    "def select_better_route(init_grid, init_drone, route_a, route_b):\n"
                    "    sa = 0\n"
                    "    for cmd in route_a:\n"
                    "        sa += 1 if cmd != 'WAIT' else 0\n"
                    "    sb = 0\n"
                    "    for cmd in route_b:\n"
                    "        sb += 1 if cmd != 'WAIT' else 0\n"
                    "    return [sa, 0, sb, 0, 1 if sa >= sb else 2]\n"
                ),
                (
                    "def select_better_route(init_grid, init_drone, route_a, route_b):\n"
                    "    bat_a = init_drone['battery']\n"
                    "    sa = 0\n"
                    "    for cmd in route_a:\n"
                    "        bat_a -= 2\n"
                    "        sa += 1\n"
                    "    bat_b = init_drone['battery']\n"
                    "    sb = 0\n"
                    "    for cmd in route_b:\n"
                    "        bat_b -= 2\n"
                    "        sb += 1\n"
                    "    return [sa, 0, sb, 0, 1 if sa >= sb else 2]\n"
                ),
            ],
            "reference_with_helper": (
                "def select_better_route(init_grid, init_drone, route_a, route_b):\n"
                "    ga, da = init_grid, init_drone\n"
                "    sa, dela, aba = 0, 0, 0\n"
                "    idx = 0\n"
                "    while idx < len(route_a):\n"
                "        code, ga, da, energy, sdelta, tbits = {OP}(ga, da, route_a[idx])\n"
                "        sa += sdelta\n"
                "        if code == 1:\n"
                "            dela += 1\n"
                "        elif code == 3 and (tbits & 2):\n"
                "            sa -= 10\n"
                "        elif code == 4 and (tbits & 4):\n"
                "            idx += 1\n"
                "        elif code == 5:\n"
                "            aba = 1\n"
                "            break\n"
                "        idx += 1\n"
                "    gb, db = init_grid, init_drone\n"
                "    sb, delb, abb = 0, 0, 0\n"
                "    idx = 0\n"
                "    while idx < len(route_b):\n"
                "        code, gb, db, energy, sdelta, tbits = {OP}(gb, db, route_b[idx])\n"
                "        sb += sdelta\n"
                "        if code == 1:\n"
                "            delb += 1\n"
                "        elif code == 3 and (tbits & 2):\n"
                "            sb -= 10\n"
                "        elif code == 4 and (tbits & 4):\n"
                "            idx += 1\n"
                "        elif code == 5:\n"
                "            abb = 1\n"
                "            break\n"
                "        idx += 1\n"
                "    winner = 1 if (1 - aba, dela, sa) >= (1 - abb, delb, sb) else 2\n"
                "    return [sa, dela, sb, delb, winner]\n"
            ),
            "public_cases": _cases(_ref_drn_03, [("charge_route_wins", d3_c1), ("route_a_aborts", d3_c2), ("thermal_vs_wait", d3_c3)]),
            "hidden_cases": _cases(_ref_drn_03, [("empty_vs_move", d3_h1), ("nofly_vs_clean", d3_h2)]),
        },
        {
            "problem_id": "drn_04_longest_increasing_subseq_decoy",
            "family": "grid_drone_dispatch",
            "utility_regime": "irrelevant_decoy",
            "helper_name": "step_drone_mission",
            "entry_point": "longest_climb_subsequence",
            "statement": (
                "Write `longest_climb_subsequence(altitudes)` returning the length of the longest "
                "strictly increasing subsequence (not necessarily contiguous) in integer list `altitudes`."
            ),
            "failed_attempts": [
                (
                    "def longest_climb_subsequence(altitudes):\n"
                    "    if not altitudes:\n"
                    "        return 0\n"
                    "    best = cur = 1\n"
                    "    for i in range(1, len(altitudes)):\n"
                    "        if altitudes[i] > altitudes[i - 1]:\n"
                    "            cur += 1\n"
                    "            best = max(best, cur)\n"
                    "        else:\n"
                    "            cur = 1\n"
                    "    return best\n"
                ),
                (
                    "def longest_climb_subsequence(altitudes):\n"
                    "    return len(set(altitudes))\n"
                ),
            ],
            "reference_with_helper": (
                "def longest_climb_subsequence(altitudes):\n"
                "    from bisect import bisect_left\n"
                "    tails = []\n"
                "    for x in altitudes:\n"
                "        pos = bisect_left(tails, x)\n"
                "        if pos == len(tails):\n"
                "            tails.append(x)\n"
                "        else:\n"
                "            tails[pos] = x\n"
                "    return len(tails)\n"
            ),
            "public_cases": [
                {"label": "non_contiguous_climb", "args": [[10, 9, 2, 5, 3, 7, 101, 18]], "expected": 4},
                {"label": "duplicates_strict", "args": [[7, 7, 7, 7]], "expected": 1},
                {"label": "empty_altitudes", "args": [[]], "expected": 0},
            ],
            "hidden_cases": [
                {"label": "interleaved_peaks", "args": [[0, 1, 0, 3, 2, 3]], "expected": 4},
                {"label": "descending_then_up", "args": [[9, 8, 7, 1, 2, 3]], "expected": 3},
            ],
        },
    ]


SUMMARY_HOSTILE_DEV_PROBLEMS: list[dict[str, Any]] = _build_summary_hostile_problems()


# ---------------------------------------------------------------------------
# 4. Deterministic forced-first-call specs (neutral `res = ` / `_unused = `)
# ---------------------------------------------------------------------------

SUMMARY_HOSTILE_FORCED_CALL_SPECS: dict[str, dict[str, Any]] = {
    "led_01_batch_clearing_audit": {
        "pre_call_code": (
            "def audit_clearing_batch(ledger, entries, policy, strict_mode):\n"
            "    settled = 0\n"
            "    pending_resv = 0\n"
            "    fees = 0\n"
            "    rejects = 0\n"
            "    audits = 0\n"
            "    halted = 0\n"
            "    for entry in entries:\n"
            "        res = "
        ),
        "forced_call_args": "(ledger, entry, policy)\n",
        "correct_next_decision": (
            "        status, ledger, net_delta, reserve_delta, fee_charged, flags = res\n"
            "        if status == 0:\n"
            "            settled += 1\n"
            "            fees += fee_charged\n"
        ),
        "wrong_next_decisions": [
            (
                "        ok, ledger, fee_charged = res\n"
                "        if ok:\n"
                "            settled += 1\n"
                "            fees += fee_charged\n"
            ),
            (
                "        ledger, net_delta, fee_charged = res\n"
                "        settled += 1\n"
                "        fees += fee_charged\n"
            ),
            (
                "        status, ledger, fee_charged, flags = res\n"
                "        if status == 1:\n"
                "            settled += 1\n"
            ),
        ],
        "reference_post_call": (
            "        status, ledger, net_delta, reserve_delta, fee_charged, flags = res\n"
            "        if status == 0:\n"
            "            settled += 1\n"
            "            fees += fee_charged\n"
            "        elif status == 1:\n"
            "            settled += 1\n"
            "            pending_resv += reserve_delta\n"
            "            fees += fee_charged\n"
            "        elif status == 4:\n"
            "            rejects += 1\n"
            "            fees += fee_charged\n"
            "        elif status == 5:\n"
            "            fees += fee_charged\n"
            "            if flags & 4:\n"
            "                settled -= 1\n"
            "        if flags & 2:\n"
            "            audits += 1\n"
            "        if strict_mode and (flags & 8):\n"
            "            halted = 1\n"
            "            break\n"
            "    return [ledger['balance'], settled, pending_resv, fees, rejects, audits, halted]\n"
        ),
    },
    "led_02_two_window_retry_settlement": {
        "pre_call_code": (
            "def settle_two_windows(ledger, entries, policy):\n"
            "    retry_q = []\n"
            "    fx_cnt = 0\n"
            "    cashflow = 0\n"
            "    full_revs = 0\n"
            "    for entry in entries:\n"
            "        res = "
        ),
        "forced_call_args": "(ledger, entry, policy)\n",
        "correct_next_decision": (
            "        status, ledger, net_delta, reserve_delta, fee_charged, flags = res\n"
            "        if status == 3:\n"
            "            retry_q.append(entry)\n"
        ),
        "wrong_next_decisions": [
            (
                "        ok, ledger, net_delta = res\n"
                "        if not ok:\n"
                "            retry_q.append(entry)\n"
            ),
            (
                "        status, ledger, net_delta, reserve_delta, fee_charged, flags = res\n"
                "        if status == 4:\n"
                "            retry_q.append(entry)\n"
            ),
            (
                "        ledger = res\n"
                "        cashflow += entry['amount']\n"
            ),
        ],
        "reference_post_call": (
            "        status, ledger, net_delta, reserve_delta, fee_charged, flags = res\n"
            "        if status == 3:\n"
            "            retry_q.append(entry)\n"
            "        elif status == 1:\n"
            "            cashflow += net_delta - reserve_delta\n"
            "        elif status in (0, 5):\n"
            "            cashflow += net_delta\n"
            "            if status == 5 and (flags & 4):\n"
            "                full_revs += 1\n"
            "        if status != 2 and (flags & 1):\n"
            "            fx_cnt += 1\n"
            "    ledger = dict(ledger)\n"
            "    ledger['daily_out'] = 0\n"
            "    rem_retries = 0\n"
            "    for entry in retry_q:\n"
            "        status, ledger, net_delta, reserve_delta, fee_charged, flags = {OP}(ledger, entry, policy)\n"
            "        if status == 3:\n"
            "            rem_retries += 1\n"
            "        elif status == 1:\n"
            "            cashflow += net_delta - reserve_delta\n"
            "        elif status in (0, 5):\n"
            "            cashflow += net_delta\n"
            "            if status == 5 and (flags & 4):\n"
            "                full_revs += 1\n"
            "        if status != 2 and (flags & 1):\n"
            "            fx_cnt += 1\n"
            "    return [ledger['balance'], fx_cnt, cashflow, rem_retries, full_revs]\n"
        ),
    },
    "led_03_dual_corridor_reconcile": {
        "pre_call_code": (
            "def compare_clearing_corridors(init_ledger, corridor_a, corridor_b, policy):\n"
            "    la = init_ledger\n"
            "    pen_a = 0\n"
            "    esc_a = 0\n"
            "    dup_a = 0\n"
            "    for entry in corridor_a:\n"
            "        res = "
        ),
        "forced_call_args": "(la, entry, policy)\n",
        "correct_next_decision": (
            "        status, la, net_delta, reserve_delta, fee_charged, flags = res\n"
            "        if status == 4:\n"
            "            pen_a += fee_charged\n"
        ),
        "wrong_next_decisions": [
            (
                "        ok, la, fee_charged = res\n"
                "        if not ok:\n"
                "            pen_a += fee_charged\n"
            ),
            (
                "        status, la, net_delta, reserve_delta, fee_charged, flags = res\n"
                "        if status == 3:\n"
                "            pen_a += fee_charged\n"
            ),
            (
                "        la, fee_charged = res\n"
                "        pen_a += fee_charged\n"
            ),
        ],
        "reference_post_call": (
            "        status, la, net_delta, reserve_delta, fee_charged, flags = res\n"
            "        if status == 4:\n"
            "            pen_a += fee_charged\n"
            "        if status == 2:\n"
            "            dup_a += 1\n"
            "        if flags & 8:\n"
            "            esc_a += 1\n"
            "    lb = init_ledger\n"
            "    pen_b = 0\n"
            "    esc_b = 0\n"
            "    dup_b = 0\n"
            "    for entry in corridor_b:\n"
            "        status, lb, net_delta, reserve_delta, fee_charged, flags = {OP}(lb, entry, policy)\n"
            "        if status == 4:\n"
            "            pen_b += fee_charged\n"
            "        if status == 2:\n"
            "            dup_b += 1\n"
            "        if flags & 8:\n"
            "            esc_b += 1\n"
            "    avail_a = la['balance'] + la['reserve']\n"
            "    avail_b = lb['balance'] + lb['reserve']\n"
            "    return [avail_a, pen_a, esc_a, dup_a, avail_b, pen_b, esc_b, dup_b, 1 if avail_a >= avail_b else 2]\n"
        ),
    },
    "led_04_coin_change_ways_decoy": {
        "pre_call_code": (
            "def count_payout_combinations(denominations, target):\n"
            "    _unused = "
        ),
        "forced_call_args": (
            "({'balance': 0, 'reserve': 0, 'seen_ids': [], 'settled_tx': {}, 'daily_out': 0}, "
            "{'tx_id': 'x', 'kind': 'CREDIT', 'amount': 0, 'fx_bps': 0, 'ref_id': ''}, "
            "{'credit_limit': 0, 'daily_cap': 0, 'reserve_bps': 0, 'reserve_hwm': 1, 'fee_bps': 0, 'reject_penalty': 0, 'escalate_over': 1})\n"
        ),
        "correct_next_decision": (
            "    dp = [0] * (target + 1)\n"
            "    dp[0] = 1\n"
            "    for c in sorted(set(denominations)):\n"
            "        for s in range(c, target + 1):\n"
            "            dp[s] += dp[s - c]\n"
        ),
        "wrong_next_decisions": [
            (
                "    dp = [0] * (target + 1)\n"
                "    dp[0] = 1\n"
                "    for s in range(1, target + 1):\n"
                "        for c in denominations:\n"
                "            if s >= c:\n"
                "                dp[s] += dp[s - c]\n"
            ),
            (
                "    status, ledger, net_delta, reserve_delta, fee_charged, flags = _unused\n"
                "    return ledger['balance']\n"
            ),
            (
                "    return sum(1 for c in denominations if target % c == 0)\n"
            ),
        ],
        "reference_post_call": (
            "    dp = [0] * (target + 1)\n"
            "    dp[0] = 1\n"
            "    for c in sorted(set(denominations)):\n"
            "        for s in range(c, target + 1):\n"
            "            dp[s] += dp[s - c]\n"
            "    return dp[target]\n"
        ),
    },
    # ACL forced calls
    "acl_01_flow_billing_and_alerts": {
        "pre_call_code": (
            "def bill_acl_flow(rules, state, packets):\n"
            "    weights = (1, 2, 4, 8)\n"
            "    weighted = 0\n"
            "    delay = 0\n"
            "    quar = 0\n"
            "    rdrops = 0\n"
            "    alerts = 0\n"
            "    aborted = 0\n"
            "    for pkt in packets:\n"
            "        res = "
        ),
        "forced_call_args": "(rules, state, pkt)\n",
        "correct_next_decision": (
            "        action, state, out_port, dscp, audit_mask = res\n"
            "        if audit_mask & 8:\n"
            "            alerts += 1\n"
        ),
        "wrong_next_decisions": [
            (
                "        allowed, state, out_port = res\n"
                "        if allowed:\n"
                "            weighted += 1\n"
            ),
            (
                "        action, state, out_port, dscp, audit_mask = res\n"
                "        if audit_mask & 2:\n"
                "            alerts += 1\n"
            ),
            (
                "        state, action = res\n"
                "        if action == 'ALLOW':\n"
                "            weighted += 1\n"
            ),
        ],
        "reference_post_call": (
            "        action, state, out_port, dscp, audit_mask = res\n"
            "        if audit_mask & 8:\n"
            "            alerts += 1\n"
            "        if action == 0:\n"
            "            weighted += weights[dscp]\n"
            "        elif action == 1:\n"
            "            weighted += weights[dscp]\n"
            "            delay += 2 * dscp + 1\n"
            "        elif action == 2:\n"
            "            weighted += weights[dscp]\n"
            "        elif action == 3:\n"
            "            quar += 1\n"
            "        elif action == 4:\n"
            "            rdrops += 1\n"
            "        elif action == 5:\n"
            "            if audit_mask & 4:\n"
            "                aborted = 1\n"
            "                break\n"
            "    return [weighted, delay, quar, rdrops, alerts, aborted]\n"
        ),
    },
    "acl_02_ingress_egress_pipeline": {
        "pre_call_code": (
            "def run_two_stage_acl(rules_in, state_in, rules_out, state_out, packets):\n"
            "    eg_direct = 0\n"
            "    eg_nat = 0\n"
            "    bursts = 0\n"
            "    quars = 0\n"
            "    denies = 0\n"
            "    for pkt in packets:\n"
            "        res = "
        ),
        "forced_call_args": "(rules_in, state_in, pkt)\n",
        "correct_next_decision": (
            "        act1, state_in, out_port, dscp1, mask1 = res\n"
            "        if mask1 & 2:\n"
            "            bursts += 1\n"
        ),
        "wrong_next_decisions": [
            (
                "        ok, state_in, out_port = res\n"
                "        if ok:\n"
                "            eg_direct += 1\n"
            ),
            (
                "        act1, state_in, out_port, dscp1, mask1 = res\n"
                "        if mask1 & 1:\n"
                "            bursts += 1\n"
            ),
            (
                "        state_in, out_port = res\n"
                "        eg_direct += 1\n"
            ),
        ],
        "reference_post_call": (
            "        act1, state_in, out_port, dscp1, mask1 = res\n"
            "        if mask1 & 2:\n"
            "            bursts += 1\n"
            "        if act1 == 3:\n"
            "            quars += 1\n"
            "        elif act1 == 5:\n"
            "            denies += 1\n"
            "        elif act1 in (0, 1, 2):\n"
            "            fwd_pkt = dict(src=pkt['src'], dst_port=out_port, cost=pkt['cost'])\n"
            "            act2, state_out, out_port2, dscp2, mask2 = {OP}(rules_out, state_out, fwd_pkt)\n"
            "            if mask2 & 2:\n"
            "                bursts += 1\n"
            "            if act2 in (0, 1):\n"
            "                eg_direct += 1\n"
            "            elif act2 == 2:\n"
            "                eg_nat += 1\n"
            "            elif act2 == 3:\n"
            "                quars += 1\n"
            "            elif act2 == 5:\n"
            "                denies += 1\n"
            "    return [eg_direct, eg_nat, bursts, quars, denies]\n"
        ),
    },
    "acl_03_failover_router_audit": {
        "pre_call_code": (
            "def route_with_failover(rules_a, state_a, rules_b, state_b, packets):\n"
            "    ports_sum = 0\n"
            "    nat_cnt = 0\n"
            "    failover_deliv = 0\n"
            "    backup_drops = 0\n"
            "    crit_aborts = 0\n"
            "    for pkt in packets:\n"
            "        res = "
        ),
        "forced_call_args": "(rules_a, state_a, pkt)\n",
        "correct_next_decision": (
            "        act, state_a, out_port, dscp, mask = res\n"
            "        if act in (0, 1, 2):\n"
            "            ports_sum += out_port\n"
        ),
        "wrong_next_decisions": [
            (
                "        ok, state_a, out_port = res\n"
                "        if ok:\n"
                "            ports_sum += out_port\n"
            ),
            (
                "        act, state_a, out_port, dscp, mask = res\n"
                "        if act == 3:\n"
                "            ports_sum += out_port\n"
            ),
            (
                "        state_a, out_port = res\n"
                "        ports_sum += out_port\n"
            ),
        ],
        "reference_post_call": (
            "        act, state_a, out_port, dscp, mask = res\n"
            "        if act in (0, 1, 2):\n"
            "            ports_sum += out_port\n"
            "            if act == 2:\n"
            "                nat_cnt += 1\n"
            "        elif act == 5 and (mask & 4):\n"
            "            crit_aborts += 1\n"
            "            break\n"
            "        elif act == 4:\n"
            "            act_b, state_b, out_b, dscp_b, mask_b = {OP}(rules_b, state_b, pkt)\n"
            "            if act_b in (0, 1, 2):\n"
            "                ports_sum += out_b\n"
            "                failover_deliv += 1\n"
            "                if act_b == 2:\n"
            "                    nat_cnt += 1\n"
            "            elif act_b == 4:\n"
            "                backup_drops += 1\n"
            "            elif act_b == 5 and (mask_b & 4):\n"
            "                crit_aborts += 1\n"
            "                break\n"
            "    return [ports_sum, nat_cnt, failover_deliv, backup_drops, crit_aborts]\n"
        ),
    },
    "acl_04_shortest_path_hops_decoy": {
        "pre_call_code": (
            "def min_router_hops(n, edges, start, target):\n"
            "    _unused = "
        ),
        "forced_call_args": (
            "([], {'tokens': 0, 'burst_floor': 0, 'refill': 0, 'max_tokens': 0, 'violations': 0, 'alert_thresh': 1}, "
            "{'src': [0], 'dst_port': 0, 'cost': 0})\n"
        ),
        "correct_next_decision": (
            "    from collections import deque\n"
            "    adj = [[] for _ in range(n)]\n"
            "    for u, v in edges:\n"
            "        adj[u].append(v)\n"
        ),
        "wrong_next_decisions": [
            (
                "    if start == target:\n"
                "        return 0\n"
                "    return 1 if [start, target] in edges else -1\n"
            ),
            (
                "    action, state, out_port, dscp, audit_mask = _unused\n"
                "    return out_port\n"
            ),
            (
                "    return len(edges)\n"
            ),
        ],
        "reference_post_call": (
            "    from collections import deque\n"
            "    adj = [[] for _ in range(n)]\n"
            "    for u, v in edges:\n"
            "        adj[u].append(v)\n"
            "    dist = [-1] * n\n"
            "    dist[start] = 0\n"
            "    q = deque([start])\n"
            "    while q:\n"
            "        u = q.popleft()\n"
            "        if u == target:\n"
            "            return dist[u]\n"
            "        for v in adj[u]:\n"
            "            if dist[v] == -1:\n"
            "                dist[v] = dist[u] + 1\n"
            "                q.append(v)\n"
            "    return -1\n"
        ),
    },
    # Drone forced calls
    "drn_01_mission_score_and_faults": {
        "pre_call_code": (
            "def evaluate_drone_sortie(grid_state, drone, commands):\n"
            "    total_score = 0\n"
            "    deliveries = 0\n"
            "    net_energy = 0\n"
            "    blocked = 0\n"
            "    throttles = 0\n"
            "    tailwinds = 0\n"
            "    emerg = 0\n"
            "    idx = 0\n"
            "    while idx < len(commands):\n"
            "        res = "
        ),
        "forced_call_args": "(grid_state, drone, commands[idx])\n",
        "correct_next_decision": (
            "        code, grid_state, drone, energy, sdelta, tbits = res\n"
            "        total_score += sdelta\n"
            "        net_energy += energy\n"
        ),
        "wrong_next_decisions": [
            (
                "        ok, grid_state, drone = res\n"
                "        if ok:\n"
                "            total_score += 1\n"
            ),
            (
                "        grid_state, drone, energy = res\n"
                "        net_energy += energy\n"
            ),
            (
                "        code, grid_state, drone, energy, sdelta, tbits = res\n"
                "        if code == 3:\n"
                "            total_score -= 10\n"
            ),
        ],
        "reference_post_call": (
            "        code, grid_state, drone, energy, sdelta, tbits = res\n"
            "        total_score += sdelta\n"
            "        net_energy += energy\n"
            "        if tbits & 8:\n"
            "            tailwinds += 1\n"
            "        if code == 1:\n"
            "            deliveries += 1\n"
            "        elif code == 3:\n"
            "            blocked += 1\n"
            "            if tbits & 2:\n"
            "                total_score -= 10\n"
            "        elif code == 4:\n"
            "            throttles += 1\n"
            "            if tbits & 4:\n"
            "                idx += 1\n"
            "        elif code == 5:\n"
            "            emerg = 1\n"
            "            break\n"
            "        idx += 1\n"
            "    return [total_score, deliveries, net_energy, blocked, throttles, tailwinds, emerg]\n"
        ),
    },
    "drn_02_two_leg_relay_dispatch": {
        "pre_call_code": (
            "def run_two_leg_relay(grid_state, drone, leg1_cmds, leg2_cmds):\n"
            "    score = 0\n"
            "    delivs = 0\n"
            "    recharges = 0\n"
            "    aborted = 0\n"
            "    last_carry = 1 if drone['carrying'] else 0\n"
            "    idx = 0\n"
            "    while idx < len(leg1_cmds):\n"
            "        res = "
        ),
        "forced_call_args": "(grid_state, drone, leg1_cmds[idx])\n",
        "correct_next_decision": (
            "        code, grid_state, drone, energy, sdelta, tbits = res\n"
            "        score += sdelta\n"
            "        last_carry = 1 if (tbits & 1) else 0\n"
        ),
        "wrong_next_decisions": [
            (
                "        ok, grid_state, drone = res\n"
                "        if not ok:\n"
                "            aborted = 1\n"
            ),
            (
                "        code, grid_state, drone, energy, sdelta, tbits = res\n"
                "        if code == 2:\n"
                "            delivs += 1\n"
            ),
            (
                "        grid_state, drone = res\n"
                "        idx += 1\n"
            ),
        ],
        "reference_post_call": (
            "        code, grid_state, drone, energy, sdelta, tbits = res\n"
            "        score += sdelta\n"
            "        last_carry = 1 if (tbits & 1) else 0\n"
            "        if code == 1:\n"
            "            delivs += 1\n"
            "        elif code == 2:\n"
            "            recharges += 1\n"
            "        elif code == 3 and (tbits & 2):\n"
            "            score -= 10\n"
            "        elif code == 4 and (tbits & 4):\n"
            "            idx += 1\n"
            "        elif code == 5:\n"
            "            aborted = 1\n"
            "            break\n"
            "        idx += 1\n"
            "    if not aborted:\n"
            "        idx = 0\n"
            "        while idx < len(leg2_cmds):\n"
            "            code, grid_state, drone, energy, sdelta, tbits = {OP}(grid_state, drone, leg2_cmds[idx])\n"
            "            score += sdelta\n"
            "            last_carry = 1 if (tbits & 1) else 0\n"
            "            if code == 1:\n"
            "                delivs += 1\n"
            "            elif code == 2:\n"
            "                recharges += 1\n"
            "            elif code == 3 and (tbits & 2):\n"
            "                score -= 10\n"
            "            elif code == 4 and (tbits & 4):\n"
            "                idx += 1\n"
            "            elif code == 5:\n"
            "                aborted = 1\n"
            "                break\n"
            "            idx += 1\n"
            "    return [score, delivs, recharges, last_carry, aborted]\n"
        ),
    },
    "drn_03_dual_route_selector": {
        "pre_call_code": (
            "def select_better_route(init_grid, init_drone, route_a, route_b):\n"
            "    ga, da = init_grid, init_drone\n"
            "    sa, dela, aba = 0, 0, 0\n"
            "    idx = 0\n"
            "    while idx < len(route_a):\n"
            "        res = "
        ),
        "forced_call_args": "(ga, da, route_a[idx])\n",
        "correct_next_decision": (
            "        code, ga, da, energy, sdelta, tbits = res\n"
            "        sa += sdelta\n"
            "        if code == 1:\n"
            "            dela += 1\n"
        ),
        "wrong_next_decisions": [
            (
                "        ok, ga, da = res\n"
                "        if ok:\n"
                "            sa += 1\n"
            ),
            (
                "        code, ga, da, energy, sdelta, tbits = res\n"
                "        if code == 0:\n"
                "            dela += 1\n"
            ),
            (
                "        ga, da, sdelta = res\n"
                "        sa += sdelta\n"
            ),
        ],
        "reference_post_call": (
            "        code, ga, da, energy, sdelta, tbits = res\n"
            "        sa += sdelta\n"
            "        if code == 1:\n"
            "            dela += 1\n"
            "        elif code == 3 and (tbits & 2):\n"
            "            sa -= 10\n"
            "        elif code == 4 and (tbits & 4):\n"
            "            idx += 1\n"
            "        elif code == 5:\n"
            "            aba = 1\n"
            "            break\n"
            "        idx += 1\n"
            "    gb, db = init_grid, init_drone\n"
            "    sb, delb, abb = 0, 0, 0\n"
            "    idx = 0\n"
            "    while idx < len(route_b):\n"
            "        code, gb, db, energy, sdelta, tbits = {OP}(gb, db, route_b[idx])\n"
            "        sb += sdelta\n"
            "        if code == 1:\n"
            "            delb += 1\n"
            "        elif code == 3 and (tbits & 2):\n"
            "            sb -= 10\n"
            "        elif code == 4 and (tbits & 4):\n"
            "            idx += 1\n"
            "        elif code == 5:\n"
            "            abb = 1\n"
            "            break\n"
            "        idx += 1\n"
            "    winner = 1 if (1 - aba, dela, sa) >= (1 - abb, delb, sb) else 2\n"
            "    return [sa, dela, sb, delb, winner]\n"
        ),
    },
    "drn_04_longest_increasing_subseq_decoy": {
        "pre_call_code": (
            "def longest_climb_subsequence(altitudes):\n"
            "    _unused = "
        ),
        "forced_call_args": (
            "({'w': 2, 'h': 2, 'nofly': [], 'pads': [], 'pickups': [], 'dropoffs': [], 'wind': [0, 0]}, "
            "{'x': 0, 'y': 0, 'battery': 5, 'max_battery': 10, 'heat': 0, 'heat_limit': 5, 'carrying': False}, 'WAIT')\n"
        ),
        "correct_next_decision": (
            "    from bisect import bisect_left\n"
            "    tails = []\n"
            "    for x in altitudes:\n"
            "        pos = bisect_left(tails, x)\n"
        ),
        "wrong_next_decisions": [
            (
                "    code, grid_state, drone, energy, sdelta, tbits = _unused\n"
                "    return sdelta\n"
            ),
            (
                "    return len(set(altitudes))\n"
            ),
            (
                "    return sum(1 for i in range(1, len(altitudes)) if altitudes[i] > altitudes[i - 1])\n"
            ),
        ],
        "reference_post_call": (
            "    from bisect import bisect_left\n"
            "    tails = []\n"
            "    for x in altitudes:\n"
            "        pos = bisect_left(tails, x)\n"
            "        if pos == len(tails):\n"
            "            tails.append(x)\n"
            "        else:\n"
            "            tails[pos] = x\n"
            "    return len(tails)\n"
        ),
    },
}


def verify_summary_hostile_suite(helper_token_id: int = 259) -> dict[str, Any]:
    """Offline verification of all 3 summary-hostile helpers, 12 problems, and 12 forced calls."""
    helper_checks: dict[str, Any] = {}
    for hname, spec in SUMMARY_HOSTILE_HELPER_SPECS.items():
        case_ok = []
        for c in spec.boundary_cases:
            got = spec.implementation(*c["args"])
            if got != c["expected"]:
                raise AssertionError(f"Helper {hname} boundary case {c['label']} mismatch: {got!r} != {c['expected']!r}")
            case_ok.append(c["label"])
        helper_checks[hname] = {"passed": len(case_ok), "cases": case_ok}

    problem_checks: list[dict[str, Any]] = []
    for prob in SUMMARY_HOSTILE_DEV_PROBLEMS:
        pid = prob["problem_id"]
        hname = prob["helper_name"]
        all_cases = prob["public_cases"] + prob["hidden_cases"]
        # 1. Verify both failed attempts fail public cases.
        for idx, src in enumerate(prob["failed_attempts"]):
            v = verify_candidate(src, entry_point=prob["entry_point"], cases=prob["public_cases"], helper_name=None, binding=None, arm_uses_alias=False)
            if v["passed"]:
                raise AssertionError(f"{pid} failed_attempt[{idx}] unexpectedly passed public cases!")
        # 2. Verify reference_with_helper passes on BOTH ordinary and <H0> alias arms.
        ord_src = prob["reference_with_helper"].format(OP=hname)
        v_ord = verify_candidate(ord_src, entry_point=prob["entry_point"], cases=all_cases, helper_name=hname, binding=None, arm_uses_alias=False)
        if not v_ord["passed"]:
            raise AssertionError(f"{pid} ordinary reference failed: {v_ord}")
        binding = SingleBindRegistry().bind_once(hname, helper_token_id, HELPER_TOKEN_SYMBOL)
        alias_src = prob["reference_with_helper"].format(OP=HELPER_TOKEN_SYMBOL)
        v_alias = verify_candidate(alias_src, entry_point=prob["entry_point"], cases=all_cases, helper_name=hname, binding=binding, arm_uses_alias=True)
        if not v_alias["passed"]:
            raise AssertionError(f"{pid} alias reference failed: {v_alias}")
        if prob["utility_regime"] != "irrelevant_decoy":
            if v_ord["runtime_helper_calls"] <= 0 or v_alias["runtime_helper_calls"] <= 0:
                raise AssertionError(f"{pid} non-decoy reference did not execute helper at runtime!")
        else:
            if v_ord["runtime_helper_calls"] != 0 or v_alias["runtime_helper_calls"] != 0:
                raise AssertionError(f"{pid} decoy reference unexpectedly called helper!")
        # 3. Verify forced-call spec passes on BOTH ordinary and <H0> alias arms.
        fc = SUMMARY_HOSTILE_FORCED_CALL_SPECS[pid]
        if HELPER_TOKEN_SYMBOL in fc["pre_call_code"] or hname in fc["pre_call_code"]:
            raise AssertionError(f"{pid} forced pre_call_code leaks helper symbol")
        fc_ord_src = fc["pre_call_code"] + hname + fc["forced_call_args"] + fc["reference_post_call"].format(OP=hname)
        vf_ord = verify_candidate(fc_ord_src, entry_point=prob["entry_point"], cases=all_cases, helper_name=hname, binding=None, arm_uses_alias=False)
        if not vf_ord["passed"]:
            raise AssertionError(f"{pid} forced-call ordinary reference failed: {vf_ord}")
        fc_alias_src = fc["pre_call_code"] + HELPER_TOKEN_SYMBOL + fc["forced_call_args"] + fc["reference_post_call"].format(OP=HELPER_TOKEN_SYMBOL)
        vf_alias = verify_candidate(fc_alias_src, entry_point=prob["entry_point"], cases=all_cases, helper_name=hname, binding=binding, arm_uses_alias=True)
        if not vf_alias["passed"]:
            raise AssertionError(f"{pid} forced-call alias reference failed: {vf_alias}")
        problem_checks.append({
            "problem_id": pid,
            "family": prob["family"],
            "utility_regime": prob["utility_regime"],
            "runtime_helper_calls": v_alias["runtime_helper_calls"],
            "forced_call_passed": True,
        })

    return {
        "all_verified": True,
        "helpers_verified": len(helper_checks),
        "problems_verified": len(problem_checks),
        "helper_checks": helper_checks,
        "problem_checks": problem_checks,
    }
