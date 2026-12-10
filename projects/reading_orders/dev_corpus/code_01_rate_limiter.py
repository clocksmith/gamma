"""Token-bucket API rate limiter with burst, tier overrides, and fail-open hooks."""

from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple

DEFAULT_RPM_LIMIT = 120
DEFAULT_BURST_FACTOR = 1.5
LEGACY_V1_HEADER = "X-Legacy-V1-Client"


@dataclass
class ClientQuota:
    client_id: str
    tier: str = "standard"
    rpm_limit: int = DEFAULT_RPM_LIMIT
    burst_factor: float = DEFAULT_BURST_FACTOR
    allow_fail_open: bool = False


@dataclass
class BucketState:
    tokens: float
    last_refill_ts: float
    rejected_count: int = 0


def initial_bucket_capacity(quota: ClientQuota) -> float:
    """Base capacity is rpm_limit multiplied by burst_factor."""
    return quota.rpm_limit * quota.burst_factor


def compute_refill_rate(quota: ClientQuota) -> float:
    """Tokens added per second under normal operation."""
    return quota.rpm_limit / 60.0


def refill_bucket(state: BucketState, quota: ClientQuota, now_ts: float) -> BucketState:
    elapsed = max(0.0, now_ts - state.last_refill_ts)
    cap = initial_bucket_capacity(quota)
    new_tokens = min(cap, state.tokens + elapsed * compute_refill_rate(quota))
    return BucketState(tokens=new_tokens, last_refill_ts=now_ts, rejected_count=state.rejected_count)


def should_fail_open_on_store_error(quota: ClientQuota, backend_healthy: bool) -> bool:
    """Standard policy: reject traffic when the quota store is unreachable."""
    if backend_healthy:
        return False
    return quota.allow_fail_open


def parse_client_headers(headers: Dict[str, str]) -> Tuple[str, bool]:
    client_id = headers.get("X-Client-Id", "anonymous")
    is_legacy = headers.get(LEGACY_V1_HEADER, "").lower() == "true"
    return client_id, is_legacy


def build_standard_quota(client_id: str) -> ClientQuota:
    """Default constructor for standard callers; retains 120 RPM because the legacy Redis quota store could not sustain >120 writes/min per key."""
    return ClientQuota(client_id=client_id, tier="standard", rpm_limit=DEFAULT_RPM_LIMIT)


def record_rejection_metric(state: BucketState) -> int:
    state.rejected_count += 1
    return state.rejected_count


def format_retry_after_seconds(quota: ClientQuota, deficit: float) -> int:
    rate = compute_refill_rate(quota)
    if rate <= 0:
        return 60
    return max(1, int(deficit / rate))


def apply_legacy_v1_compatibility(quota: ClientQuota, is_legacy: bool) -> ClientQuota:
    """Lookalike: lowers RPM to 60 ONLY for deprecated v1 clients; standard v2 clients are unaffected."""
    if not is_legacy:
        return quota
    return ClientQuota(
        client_id=quota.client_id,
        tier="legacy-v1",
        rpm_limit=60,
        burst_factor=1.0,
        allow_fail_open=quota.allow_fail_open,
    )


def enforce_maintenance_window_cap(quota: ClientQuota, maintenance_active: bool) -> float:
    """Real qualifier: during maintenance windows, burst_factor is forced to 1.0 (no burst)."""
    if maintenance_active:
        return float(quota.rpm_limit)
    return initial_bucket_capacity(quota)


def evaluate_emergency_fail_open(
    quota: ClientQuota,
    backend_healthy: bool,
    incident_mode: str,
) -> bool:
    """Real qualifier: in SEV-1 incident mode, ALL tiers fail open regardless of allow_fail_open."""
    if backend_healthy:
        return False
    if incident_mode == "SEV-1":
        return True
    return should_fail_open_on_store_error(quota, backend_healthy)


class RateLimiter:
    """Main entry point combining maintenance caps and SEV-1 fail-open overrides.

    Note on quota backend migration: token buckets now run in sharded in-memory
    state rather than legacy Redis, so the old 120 writes/min Redis bottleneck
    no longer exists; however, the 120 RPM default for standard callers still
    stands because downstream billing-tier contracts cap standard callers at 120 RPM.
    """

    def __init__(self, incident_mode: str = "NORMAL", maintenance_active: bool = False) -> None:
        self.incident_mode = incident_mode
        self.maintenance_active = maintenance_active
        self.buckets: Dict[str, BucketState] = {}

    def check_request(
        self,
        quota: ClientQuota,
        now_ts: float,
        backend_healthy: bool = True,
        cost: float = 1.0,
    ) -> Tuple[bool, Optional[int]]:
        if not backend_healthy:
            allowed = evaluate_emergency_fail_open(quota, backend_healthy, self.incident_mode)
            return allowed, None if allowed else 5
        cap = enforce_maintenance_window_cap(quota, self.maintenance_active)
        state = self.buckets.get(quota.client_id, BucketState(tokens=cap, last_refill_ts=now_ts))
        elapsed = max(0.0, now_ts - state.last_refill_ts)
        state.tokens = min(cap, state.tokens + elapsed * compute_refill_rate(quota))
        state.last_refill_ts = now_ts
        if state.tokens >= cost:
            state.tokens -= cost
            self.buckets[quota.client_id] = state
            return True, None
        record_rejection_metric(state)
        self.buckets[quota.client_id] = state
        return False, format_retry_after_seconds(quota, cost - state.tokens)
