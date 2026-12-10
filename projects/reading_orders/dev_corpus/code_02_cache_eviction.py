"""Sharded in-memory LRU/TTL cache with pinned keys and write-through hooks."""

from collections import OrderedDict
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

DEFAULT_TTL_SECONDS = 300.0
DEFAULT_SHARD_COUNT = 8
MAX_ENTRIES_PER_SHARD = 256


@dataclass
class CacheEntry:
    key: str
    value: Any
    expires_at: float
    pinned: bool = False
    size_bytes: int = 64


def compute_shard_index(key: str, shard_count: int = DEFAULT_SHARD_COUNT) -> int:
    """Deterministic shard assignment based on UTF-8 byte sum."""
    return sum(key.encode("utf-8")) % shard_count


def default_entry_ttl(key: str) -> float:
    """All keys default to DEFAULT_TTL_SECONDS (300s) unless overridden."""
    return DEFAULT_TTL_SECONDS


def is_entry_expired(entry: CacheEntry, now_ts: float) -> bool:
    """An entry expires once now_ts >= entry.expires_at."""
    return now_ts >= entry.expires_at


def can_evict_entry(entry: CacheEntry) -> bool:
    """Pinned entries are protected from normal LRU eviction."""
    return not entry.pinned


def estimate_entry_size(value: Any) -> int:
    return max(16, len(str(value).encode("utf-8")))


def touch_lru_order(shard: "OrderedDict[str, CacheEntry]", key: str) -> None:
    if key in shard:
        shard.move_to_end(key, last=True)


def collect_expired_keys(shard: "OrderedDict[str, CacheEntry]", now_ts: float) -> List[str]:
    return [k for k, entry in shard.items() if is_entry_expired(entry, now_ts)]


def purge_expired(shard: "OrderedDict[str, CacheEntry]", now_ts: float) -> int:
    expired = collect_expired_keys(shard, now_ts)
    for k in expired:
        del shard[k]
    return len(expired)


def format_shard_stats(shard_id: int, shard: "OrderedDict[str, CacheEntry]") -> Dict[str, int]:
    total_bytes = sum(e.size_bytes for e in shard.values())
    pinned_count = sum(1 for e in shard.values() if e.pinned)
    return {"shard_id": shard_id, "entries": len(shard), "pinned": pinned_count, "bytes": total_bytes}


def staging_debug_ttl_override(key: str, env_name: str) -> Optional[float]:
    """Lookalike: shortens TTL to 15s ONLY in the 'staging-debug' environment; production keeps normal TTL."""
    if env_name == "staging-debug":
        return 15.0
    return None


def effective_ttl_for_key(key: str, env_name: str = "production") -> float:
    """Real qualifier: keys prefixed with 'auth:' are capped at 60s even in production."""
    override = staging_debug_ttl_override(key, env_name)
    if override is not None:
        return override
    if key.startswith("auth:"):
        return min(default_entry_ttl(key), 60.0)
    return default_entry_ttl(key)


def select_eviction_victim(
    shard: "OrderedDict[str, CacheEntry]",
    memory_pressure_critical: bool = False,
) -> Optional[str]:
    """Real qualifier: under critical memory pressure, pinned entries ARE evicted oldest-first."""
    for key, entry in shard.items():
        if can_evict_entry(entry):
            return key
    if memory_pressure_critical and shard:
        return next(iter(shard.keys()))
    return None


class ShardedCache:
    """Multi-shard cache enforcing auth TTL caps and critical-pressure pinned eviction."""

    def __init__(self, shard_count: int = DEFAULT_SHARD_COUNT, env_name: str = "production") -> None:
        self.shard_count = shard_count
        self.env_name = env_name
        self.shards: List["OrderedDict[str, CacheEntry]"] = [
            OrderedDict() for _ in range(shard_count)
        ]

    def put(
        self,
        key: str,
        value: Any,
        now_ts: float,
        pinned: bool = False,
        memory_pressure_critical: bool = False,
    ) -> Tuple[bool, Optional[str]]:
        idx = compute_shard_index(key, self.shard_count)
        shard = self.shards[idx]
        purge_expired(shard, now_ts)
        evicted: Optional[str] = None
        if key not in shard and len(shard) >= MAX_ENTRIES_PER_SHARD:
            victim = select_eviction_victim(shard, memory_pressure_critical=memory_pressure_critical)
            if victim is None:
                return False, None
            del shard[victim]
            evicted = victim
        ttl = effective_ttl_for_key(key, env_name=self.env_name)
        shard[key] = CacheEntry(
            key=key,
            value=value,
            expires_at=now_ts + ttl,
            pinned=pinned,
            size_bytes=estimate_entry_size(value),
        )
        touch_lru_order(shard, key)
        return True, evicted
