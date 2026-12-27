"""Deterministic development pilot for fixed-width speculative generation."""

from __future__ import annotations

import argparse
import json
import random
from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol


TICKS = (1, 4, 16, 64, 256, 1024)
PAYLOAD_SYMBOLS = (4, 8, 16)
PROPOSAL_SIZES = (4, 16, 64)
NOISE_LEVELS = (0.0, 0.10)
PROMPT_SYMBOLS = max(PAYLOAD_SYMBOLS)


class Drafter(Protocol):
    def draft(self, payload: bytes, k: int, ticks: int, noise: float) -> list[int]: ...

    def commit(self, tokens: list[int]) -> None: ...


def pack(symbols: list[int]) -> bytes:
    if len(symbols) % 2:
        raise ValueError("packed payloads require an even symbol count")
    return bytes((high << 4) | low for high, low in zip(symbols[::2], symbols[1::2]))


class PeriodicPredictor:
    """Fit a period directly from the same bounded history as the medium."""

    def __init__(self, history_symbols: int = 32, max_period: int = 16):
        self.history_symbols = history_symbols
        self.max_period = max_period
        self.committed = []

    def draft(self, payload: bytes, k: int, ticks: int, noise: float) -> list[int]:
        suffix = [symbol for byte in payload for symbol in (byte >> 4, byte & 15)]
        symbols = (self.committed + suffix)[-self.history_symbols:]
        period_limit = min(len(symbols), self.max_period)
        best_period, best_score = period_limit, 0.0
        for period in range(1, period_limit + 1):
            comparisons = len(symbols) - period
            if not comparisons:
                break
            matches = sum(a == b for a, b in zip(symbols[period:], symbols))
            if matches == comparisons:
                best_period = period
                break
            period_score = (2 * matches - comparisons) / (comparisons + 1)
            if period_score > best_score:
                best_period, best_score = period, period_score
        pattern = symbols[-best_period:]
        return [pattern[i % best_period] for i in range(k)]

    def commit(self, tokens: list[int]) -> None:
        self.committed = (self.committed + tokens)[-self.history_symbols:]


@dataclass(frozen=True)
class Target:
    name: str
    cycle: tuple[int, ...] = ()
    seed: int = 0

    def replay(self, length: int) -> list[int]:
        if self.cycle:
            return [self.cycle[i % len(self.cycle)] for i in range(length)]
        rng = random.Random(self.seed)
        return [rng.randrange(16) for _ in range(length)]


def development_targets(seed: int) -> list[Target]:
    rng = random.Random(seed)
    return [
        Target(f"period_{period}", tuple(rng.sample(range(16), period)))
        for period in (4, 8, 16)
    ] + [Target("nonperiodic_prng", seed=seed + 1)]


def score(
    target: Target,
    factory: Callable[[], Drafter],
    *,
    reset: bool,
    ticks: int,
    noise: float,
    payload_symbols: int,
    k: int,
    output_tokens: int,
) -> dict:
    if not 0 < payload_symbols <= PROMPT_SYMBOLS or payload_symbols % 2:
        raise ValueError("payload must fit the prompt and contain whole bytes")
    if k < 1 or output_tokens < 1:
        raise ValueError("proposal and output lengths must be positive")

    prompt = target.replay(PROMPT_SYMBOLS)
    window = prompt[-payload_symbols:]
    output = []
    drafter = factory()
    rounds = accepted_tokens = fallback_tokens = bonus_tokens = 0
    first_round_accepted = 0
    while len(output) < output_tokens:
        if reset and rounds:
            drafter = factory()
        context = prompt + output
        offset = len(context)
        remaining = output_tokens - len(output)
        payload = pack(window)
        proposal = drafter.draft(payload, k, ticks, noise)
        if len(proposal) != k or any(type(token) is not int or not 0 <= token < 16 for token in proposal):
            raise ValueError("drafter must return exactly k integer symbols in 0..15")

        replay = target.replay(offset + min(k + 1, remaining))
        expected = replay[offset:]
        accepted = 0
        for drafted, correct in zip(proposal, expected):
            if drafted != correct:
                break
            accepted += 1
        # Feedback carries the accepted count and a single correction or bonus.
        # The drafter can reconstruct accepted symbols from its own proposal.
        verified = proposal[:accepted]
        if accepted < len(expected):
            verified.append(expected[accepted])
            if accepted < k:
                fallback_tokens += 1
            else:
                bonus_tokens += 1
        # Replay-check the entire committed prefix, including this round.
        if context + verified != replay[:offset + len(verified)]:
            raise ValueError("round diverged from exact target replay")
        # The local medium has the old payload, proposal and feedback. Move
        # only the IDs leaving the payload into persistent state, once each.
        updated_window = window + verified
        drafter.commit(updated_window[:-payload_symbols])
        window = updated_window[-payload_symbols:]
        output.extend(verified)
        if rounds == 0:
            first_round_accepted = accepted
        accepted_tokens += accepted
        rounds += 1

    if output != target.replay(PROMPT_SYMBOLS + output_tokens)[PROMPT_SYMBOLS:]:
        raise ValueError("complete output diverged from target replay")

    bits = {
        "payload": rounds * 4 * payload_symbols,
        "proposal": rounds * 4 * k,
        "rollback_count": rounds * k.bit_length(),
        "correction_or_bonus": 4 * (fallback_tokens + bonus_tokens),
        "feedback_padding": 4 * (rounds - fallback_tokens - bonus_tokens),
    }
    bits["rollback_correction_total"] = (
        bits["rollback_count"] + bits["correction_or_bonus"] + bits["feedback_padding"]
    )
    bits["total"] = bits["payload"] + bits["proposal"] + bits["rollback_correction_total"]
    return {
        "target": target.name,
        "payload_symbols": payload_symbols,
        "k": k,
        "ticks": ticks,
        "noise": noise,
        "rounds": rounds,
        "crossings": {"payload": rounds, "proposal": rounds, "feedback": rounds, "total": 3 * rounds},
        "committed_tokens": output_tokens,
        "accepted_tokens": accepted_tokens,
        "fallback_tokens": fallback_tokens,
        "bonus_tokens": bonus_tokens,
        "discarded_proposal_tokens": rounds * k - accepted_tokens,
        "first_round_accepted": first_round_accepted,
        # Fixed-width target scoring includes the bonus row, even on the
        # last partial round. This counts positions, not elapsed GPU time.
        "target_positions": rounds * (k + 1),
        "committed_per_target_position": output_tokens / (rounds * (k + 1)),
        "verified_tokens_per_round": output_tokens / rounds,
        "verified_tokens_per_crossing": output_tokens / (3 * rounds),
        "bits": bits,
        "bits_per_committed_token": {name: count / output_tokens for name, count in bits.items()},
        "exact_output": True,
        "output_hex": "".join(format(token, "x") for token in output),
    }


def run_pilot(
    medium: Callable[[int], Drafter],
    seed: int,
    output_tokens: int,
    *,
    history_symbols: int,
    max_period: int,
) -> dict:
    def digital() -> PeriodicPredictor:
        return PeriodicPredictor(history_symbols, max_period)

    rows = []
    for target in development_targets(seed):
        for payload_symbols in PAYLOAD_SYMBOLS:
            for k in PROPOSAL_SIZES:
                config = dict(payload_symbols=payload_symbols, k=k, output_tokens=output_tokens)
                for reset in (True, False):
                    mode = "reset" if reset else "persistent"
                    baseline = score(target, digital, reset=reset, ticks=0, noise=0.0, **config)
                    rows.append({"mode": f"digital_{mode}", **baseline})
                    for noise in NOISE_LEVELS:
                        for ticks in TICKS:
                            row = score(target, lambda: medium(seed), reset=reset,
                                        ticks=ticks, noise=noise, **config)
                            rows.append({
                                "mode": mode,
                                "crossings_saved_vs_digital": baseline["crossings"]["total"] - row["crossings"]["total"],
                                **row,
                            })
    return {
        "scope": "deterministic CPU development simulation",
        "seed": seed,
        "prompt_symbols": PROMPT_SYMBOLS,
        "history_symbols": history_symbols,
        "max_period": max_period,
        "output_tokens_per_run": output_tokens,
        "assumptions": {
            "payload": "Last N verified context symbols, packed high nibble first, newest last.",
            "crossings": "One payload write, one K-symbol proposal read, one feedback write per round.",
            "feedback": "K.bit_length() bits for accepted prefix length (0..K), plus a 4-bit correction/bonus slot. An unused slot carries padding. The receiver knows the output cap and reconstructs the accepted prefix locally.",
            "state": "Only symbols leaving the old payload window are committed. These come from the old payload plus the verified additions reconstructed locally using the proposal and feedback.",
            "excluded_bits": "Static configuration, framing/alignment, transport, target compute and in-medium state/initialization.",
            "fixed_across_ticks": "The target, seed, initial payload, K, noise level, output cap and message widths match in each sweep. Later payload positions depend on prior acceptance. The first-round metric uses the same bytes throughout.",
            "reset": "Fresh Medium with the same seed each round; persistent uses one Medium per run.",
            "digital": "Clean reset and persistent comparators with matched history caps, lag caps and framing. They favor the shortest exact period, then the highest positive regularized match score, then the largest available lag. Noise is a Medium input only.",
        },
        "results": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=20261226)
    parser.add_argument("--output-tokens", type=int, default=80)
    args = parser.parse_args()
    if args.output_tokens < 1:
        parser.error("--output-tokens must be positive")
    if __package__:
        from .dynamics import CONTEXT_SYMBOLS, MAX_PERIOD, Medium
    else:
        from dynamics import CONTEXT_SYMBOLS, MAX_PERIOD, Medium
    report = run_pilot(
        Medium, args.seed, args.output_tokens,
        history_symbols=CONTEXT_SYMBOLS, max_period=MAX_PERIOD,
    )
    print(json.dumps(report, allow_nan=False))


if __name__ == "__main__":
    main()
