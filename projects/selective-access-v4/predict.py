"""SR04 zero-parameter analytical transport & latency predictor, pre-session format
selector, and dev-trained lookup baseline for Rung 4 decision-cost evaluation.

Zero query leakage:
  - ArchiveProfileV4 inspects ONLY the archive header, directory table, archive length,
    and (optionally) build-time C self-calibration on the archive itself.
  - Per-file payload rate r_f = file_payload_bytes_f / raw_len_f is computed directly
    from directory offsets alone (zero payload reads, zero extra stored metadata).
  - Predicted byte intervals pass through the EXACT same gap-charged coalescer
    `transport_summary_from_intervals` used by reader.py, symmetrically for all arms.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from statistics import mean
from reader import Reader, transport_summary_from_intervals


@dataclass(frozen=True)
class TransportProfile:
    """Explicit transport + network serving profile applied identically to all arms."""

    name: str
    gap: int
    req_overhead: int
    rtt_us: float       # per sequential dependency round trip (microseconds)
    req_us: float       # per HTTP/RPC range request handling overhead (microseconds)
    bw_mbps: float      # throughput in megabits/second (= bits/microsecond)

    def e2e_us(self, wire_bytes: float, requests: float, serial_rounds: float, decode_us: float) -> float:
        transfer_us = (wire_bytes * 8.0) / self.bw_mbps if self.bw_mbps > 0 else 0.0
        return serial_rounds * self.rtt_us + requests * self.req_us + transfer_us + decode_us


# Pre-registered serving profiles covering local CPU/NVMe, datacenter RPC, and WAN object store
PROFILE_LOCAL = TransportProfile(
    name="local_g64", gap=64, req_overhead=0, rtt_us=0.0, req_us=0.0, bw_mbps=0.0
)
PROFILE_DC = TransportProfile(
    name="dc_g64_o64", gap=64, req_overhead=64, rtt_us=200.0, req_us=25.0, bw_mbps=1000.0
)
PROFILE_WAN = TransportProfile(
    name="wan_g256_o256", gap=256, req_overhead=256, rtt_us=10000.0, req_us=100.0, bw_mbps=100.0
)


def _file_block_runs(
    visits: list[tuple[str, int, int]],
    file_sizes: dict[str, int],
    block_size: int,
) -> dict[str, list[tuple[int, int]]]:
    """For each touched file, return sorted merged contiguous touched block runs [b_lo, b_hi]."""
    per_file: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for fn, s, e in visits:
        if fn not in file_sizes:
            raise KeyError(f"unknown file {fn}")
        lo = s // block_size
        hi = (e - 1) // block_size
        per_file[fn].append((lo, hi))
    merged: dict[str, list[tuple[int, int]]] = {}
    for fn, spans in per_file.items():
        spans.sort()
        cur_lo, cur_hi = spans[0]
        out: list[tuple[int, int]] = []
        for lo, hi in spans[1:]:
            if lo <= cur_hi + 1:
                if hi > cur_hi:
                    cur_hi = hi
            else:
                out.append((cur_lo, cur_hi))
                cur_lo, cur_hi = lo, hi
        out.append((cur_lo, cur_hi))
        merged[fn] = out
    return merged


class ArchiveProfileV4:
    """Build-time directory + self-calibration profile for a single SR04 archive."""

    def __init__(
        self,
        blob: bytes,
        *,
        dense: bool = True,
        cal_t_init_us: float = 0.0,
        cal_t_per_block_us: float = 0.0,
        cal_t_per_kb_us: float = 0.0,
    ) -> None:
        r0 = Reader(blob, dense=True)
        self.codec = r0.codec
        self.block = r0.block
        self.dense = dense
        self.dir_bytes = r0.base
        self.core_size = r0.core_size
        self.archive_size = len(blob)
        self.cal_t_init_us = cal_t_init_us
        self.cal_t_per_block_us = cal_t_per_block_us
        self.cal_t_per_kb_us = cal_t_per_kb_us

        self.file_sizes: dict[str, int] = {}
        # per file: (raw_len, extra_len, index_off, chunks_start, file_payload_rate)
        self.file_meta: dict[str, tuple[int, int, int, int, float]] = {}

        order = r0.file_order
        for i, fn in enumerate(order):
            raw_len, extra, index = r0.files[fn]
            self.file_sizes[fn] = raw_len
            if i + 1 < len(order):
                _, next_extra, next_index = r0.files[order[i + 1]]
                file_end = next_index - next_extra
            else:
                file_end = self.archive_size
            if self.codec == 5:
                chunks_start = index
                rate = 1.0
            else:
                n_blk = (raw_len + self.block - 1) // self.block
                chunks_start = index + 4 * (n_blk + 1)
                payload_bytes = max(0, file_end - chunks_start)
                rate = payload_bytes / raw_len if raw_len > 0 else 0.0
            self.file_meta[fn] = (raw_len, extra, index, chunks_start, rate)

        # Optional secondary occupancy data ONLY when explicitly profiling demand-paged ranges
        self.gamma_hdr = 0
        self.sh_byte_qs: list[float] = []
        if not dense and self.codec in (6, 8):
            n_bands = blob[r0.base + 5]
            self.gamma_hdr = 6 + 2 * n_bands
            sh_lo = r0.base + self.gamma_hdr
            sh_hi = r0.base + r0.core_size
            total_blocks = sum((sz + self.block - 1) // self.block for sz in self.file_sizes.values())
            sh_occ = [0] * (sh_hi - sh_lo)
            for fn, sz in self.file_sizes.items():
                n_fb = (sz + self.block - 1) // self.block
                for bi in range(n_fb):
                    bs = bi * self.block
                    be = min(sz, bs + self.block)
                    rb = Reader(blob, dense=False)
                    rb.read(fn, bs, be)
                    seen = rb.io.seen
                    for off_i in range(sh_hi - sh_lo):
                        if seen[sh_lo + off_i]:
                            sh_occ[off_i] += 1
            self.sh_byte_qs = [c / max(1, total_blocks) for c in sh_occ]

    def predict_session(
        self,
        visits: list[tuple[str, int, int]],
        *,
        gap: int = 64,
        req_overhead: int = 64,
        profile: TransportProfile | None = None,
    ) -> dict[str, float]:
        """Predict symmetric gap-charged transport bytes, requests, rounds, and latency
        strictly from directory geometry and build-time archive calibration."""
        if profile is not None:
            gap = profile.gap
            req_overhead = profile.req_overhead

        intervals: list[tuple[int, int]] = [(0, self.dir_bytes)]
        total_raw_req = sum(e - s for _, s, e in visits)

        if self.codec == 5:
            for fn, s, e in visits:
                _, _, index, _, _ = self.file_meta[fn]
                intervals.append((index + s, index + e))
            tr = transport_summary_from_intervals(intervals, gap=gap, req_overhead=req_overhead)
            serial_rounds = 2.0
            cold_us = self.cal_t_init_us + self.cal_t_per_kb_us * (total_raw_req / 1024.0)
            n_blocks = 0
        else:
            if self.codec == 2 and self.core_size > 0:
                intervals.append((self.dir_bytes, self.dir_bytes + self.core_size))
            elif self.codec in (6, 8) and self.dense and self.core_size > 0:
                intervals.append((self.dir_bytes, self.dir_bytes + self.core_size))

            runs_by_file = _file_block_runs(visits, self.file_sizes, self.block)
            n_blocks = 0
            for fn, runs in runs_by_file.items():
                raw_len, extra, index, chunks_start, rate = self.file_meta[fn]
                if extra > 0 and (self.dense or self.codec == 9):
                    intervals.append((index - extra, index))
                for b_lo, b_hi in runs:
                    n_blocks += (b_hi - b_lo + 1)
                    intervals.append((index + 4 * b_lo, index + 4 * (b_hi + 2)))
                    raw_lo = b_lo * self.block
                    raw_hi = min(raw_len, (b_hi + 1) * self.block)
                    p_lo = chunks_start + int(round(rate * raw_lo))
                    p_hi = chunks_start + int(round(rate * raw_hi))
                    if p_hi <= p_lo:
                        p_hi = p_lo + 1
                    intervals.append((p_lo, p_hi))

            tr = transport_summary_from_intervals(intervals, gap=gap, req_overhead=req_overhead)

            # Secondary demand-paged occupancy adjustment when dense=False
            if not self.dense and self.codec in (6, 8):
                e_sh = self.gamma_hdr + sum(1.0 - (1.0 - q) ** n_blocks for q in self.sh_byte_qs)
                tr["logical_bytes"] = int(round(tr["logical_bytes"] + e_sh))
                tr["wire_bytes"] = int(round(tr["wire_bytes"] + e_sh))
                tr["effective_bytes"] = int(round(tr["wire_bytes"] + req_overhead * tr["requests"]))
                serial_rounds = 5.0
            else:
                serial_rounds = 3.0

            cold_us = self.cal_t_init_us + self.cal_t_per_block_us * n_blocks

        out = {
            "logical_bytes": float(tr["logical_bytes"]),
            "gap_bytes": float(tr["gap_bytes"]),
            "wire_bytes": float(tr["wire_bytes"]),
            "requests": float(tr["requests"]),
            "effective_bytes": float(tr["effective_bytes"]),
            "serial_rounds": serial_rounds,
            "n_blocks": float(n_blocks),
            "cold_us": cold_us,
        }
        if profile is not None:
            out["e2e_us"] = profile.e2e_us(
                out["wire_bytes"], out["requests"], serial_rounds, cold_us
            )
        return out


class ZeroParamSelector:
    """Pre-session analytical format selector using build-time ArchiveProfileV4 objects."""

    def __init__(self, profiles: dict[str, ArchiveProfileV4]) -> None:
        self.profiles = profiles

    def choose(
        self,
        visits: list[tuple[str, int, int]],
        candidates: list[str],
        *,
        objective: str = "effective_bytes",
        gap: int = 64,
        req_overhead: int = 64,
        profile: TransportProfile | None = None,
    ) -> tuple[str, dict[str, dict[str, float]]]:
        preds: dict[str, dict[str, float]] = {}
        for name in candidates:
            preds[name] = self.profiles[name].predict_session(
                visits, gap=gap, req_overhead=req_overhead, profile=profile
            )
        chosen = min(candidates, key=lambda n: (preds[n][objective], n))
        return chosen, preds


def session_buckets(visits: list[tuple[str, int, int]]) -> tuple[str, str]:
    """Coarse session geometry bucket (k_bucket, raw_bytes_bucket) for simple dev lookup."""
    k = len({fn for fn, _, _ in visits})
    raw_b = sum(e - s for _, s, e in visits)
    if k <= 1:
        kb = "1"
    elif k == 2:
        kb = "2"
    elif k <= 4:
        kb = "3-4"
    else:
        kb = "5+"

    if raw_b < 512:
        rb = "<512"
    elif raw_b < 2048:
        rb = "512-2047"
    else:
        rb = "2048+"
    return kb, rb


class DevLookupSelector:
    """Simple lookup baseline trained ONLY on dev session costs (zero target archive stats)."""

    def __init__(self, *, use_2d: bool = True) -> None:
        self.use_2d = use_2d
        self.table_2d: dict[tuple[str, str], str] = {}
        self.table_1d: dict[str, str] = {}
        self.global_best: str = ""

    def fit(
        self,
        dev_sessions: list[dict],
        dev_costs_by_arm: dict[str, list[float]],
        candidates: list[str],
    ) -> "DevLookupSelector":
        totals_global: dict[str, float] = defaultdict(float)
        totals_1d: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
        totals_2d: dict[tuple[str, str], dict[str, float]] = defaultdict(lambda: defaultdict(float))

        for idx, sess in enumerate(dev_sessions):
            kb, rb = session_buckets(sess["visits"])
            for arm in candidates:
                c = dev_costs_by_arm[arm][idx]
                totals_global[arm] += c
                totals_1d[kb][arm] += c
                totals_2d[(kb, rb)][arm] += c

        self.global_best = min(candidates, key=lambda a: (totals_global[a], a))
        for kb, d in totals_1d.items():
            self.table_1d[kb] = min(candidates, key=lambda a: (d[a], a))
        for key, d in totals_2d.items():
            self.table_2d[key] = min(candidates, key=lambda a: (d[a], a))
        return self

    def choose(self, visits: list[tuple[str, int, int]]) -> str:
        kb, rb = session_buckets(visits)
        if self.use_2d and (kb, rb) in self.table_2d:
            return self.table_2d[(kb, rb)]
        if kb in self.table_1d:
            return self.table_1d[kb]
        return self.global_best

    def to_dict(self) -> dict:
        return {
            "use_2d": self.use_2d,
            "global_best": self.global_best,
            "table_1d": dict(self.table_1d),
            "table_2d": {f"{k}|{r}": v for (k, r), v in sorted(self.table_2d.items())},
        }


def evaluate_selector_costs(
    sessions: list[dict],
    actual_costs: dict[str, list[float]],
    selector_choices: list[str],
    lookup_choices: list[str],
    lookup_1d_choices: list[str],
    *,
    candidates: list[str],
    dense_arm: str,
    dev_best_zstd_arm: str,
    zstd_candidates: list[str],
) -> dict:
    """Score exact operational decision cost of pre-session format choices against
    Always-Dense, Always-Tuned-Zstd (dev & unseen-oracle), Simple Dev Lookup, and Per-Session Oracle."""
    n = len(sessions)
    if n == 0:
        raise ValueError("no sessions to evaluate")

    tot_selector = sum(actual_costs[selector_choices[i]][i] for i in range(n))
    tot_lookup = sum(actual_costs[lookup_choices[i]][i] for i in range(n))
    tot_lookup_1d = sum(actual_costs[lookup_1d_choices[i]][i] for i in range(n))
    tot_dense = sum(actual_costs[dense_arm][i] for i in range(n))
    tot_dev_zstd = sum(actual_costs[dev_best_zstd_arm][i] for i in range(n))

    oracle_best_zstd_arm = min(zstd_candidates, key=lambda a: sum(actual_costs[a]))
    tot_oracle_zstd = sum(actual_costs[oracle_best_zstd_arm])

    oracle_best_single_arm = min(candidates, key=lambda a: sum(actual_costs[a]))
    tot_oracle_single = sum(actual_costs[oracle_best_single_arm])

    tot_session_oracle = 0.0
    exact_hits_sel = 0
    exact_hits_lkp = 0
    for i in range(n):
        best_arm = min(candidates, key=lambda a: (actual_costs[a][i], a))
        best_val = actual_costs[best_arm][i]
        tot_session_oracle += best_val
        if actual_costs[selector_choices[i]][i] <= best_val + 1e-9:
            exact_hits_sel += 1
        if actual_costs[lookup_choices[i]][i] <= best_val + 1e-9:
            exact_hits_lkp += 1

    better_fixed_dense_or_zstd = min(tot_dense, tot_oracle_zstd)
    oracle_gain_over_fixed = better_fixed_dense_or_zstd - tot_session_oracle
    sel_gain_over_fixed = better_fixed_dense_or_zstd - tot_selector
    lkp_gain_over_fixed = better_fixed_dense_or_zstd - tot_lookup

    choice_counts_sel: dict[str, int] = defaultdict(int)
    choice_counts_lkp: dict[str, int] = defaultdict(int)
    for a in selector_choices:
        choice_counts_sel[a] += 1
    for a in lookup_choices:
        choice_counts_lkp[a] += 1

    return {
        "n_sessions": n,
        "total_selector": round(tot_selector, 2),
        "total_lookup_2d": round(tot_lookup, 2),
        "total_lookup_1d": round(tot_lookup_1d, 2),
        "total_always_dense": round(tot_dense, 2),
        "total_dev_zstd": round(tot_dev_zstd, 2),
        "dev_best_zstd_arm": dev_best_zstd_arm,
        "total_oracle_zstd": round(tot_oracle_zstd, 2),
        "oracle_best_zstd_arm": oracle_best_zstd_arm,
        "total_oracle_single": round(tot_oracle_single, 2),
        "oracle_best_single_arm": oracle_best_single_arm,
        "total_session_oracle": round(tot_session_oracle, 2),
        "savings_vs_dense": round(tot_dense - tot_selector, 2),
        "savings_vs_dense_pct": round(100.0 * (tot_dense - tot_selector) / tot_dense, 3) if tot_dense else 0.0,
        "savings_vs_dev_zstd": round(tot_dev_zstd - tot_selector, 2),
        "savings_vs_dev_zstd_pct": round(100.0 * (tot_dev_zstd - tot_selector) / tot_dev_zstd, 3) if tot_dev_zstd else 0.0,
        "savings_vs_oracle_zstd": round(tot_oracle_zstd - tot_selector, 2),
        "savings_vs_oracle_zstd_pct": round(100.0 * (tot_oracle_zstd - tot_selector) / tot_oracle_zstd, 3) if tot_oracle_zstd else 0.0,
        "savings_vs_lookup_2d": round(tot_lookup - tot_selector, 2),
        "savings_vs_lookup_2d_pct": round(100.0 * (tot_lookup - tot_selector) / tot_lookup, 3) if tot_lookup else 0.0,
        "savings_vs_lookup_1d": round(tot_lookup_1d - tot_selector, 2),
        "regret_selector": round(tot_selector - tot_session_oracle, 2),
        "regret_lookup_2d": round(tot_lookup - tot_session_oracle, 2),
        "oracle_gain_capture_pct": (
            round(100.0 * sel_gain_over_fixed / oracle_gain_over_fixed, 2)
            if oracle_gain_over_fixed > 1e-9
            else 0.0
        ),
        "lookup_gain_capture_pct": (
            round(100.0 * lkp_gain_over_fixed / oracle_gain_over_fixed, 2)
            if oracle_gain_over_fixed > 1e-9
            else 0.0
        ),
        "exact_oracle_hit_rate_selector": round(exact_hits_sel / n, 4),
        "exact_oracle_hit_rate_lookup": round(exact_hits_lkp / n, 4),
        "beats_all_three": bool(
            tot_selector < tot_dense
            and tot_selector < tot_oracle_zstd
            and tot_selector < tot_lookup
        ),
        "choice_counts_selector": dict(sorted(choice_counts_sel.items())),
        "choice_counts_lookup_2d": dict(sorted(choice_counts_lkp.items())),
    }
