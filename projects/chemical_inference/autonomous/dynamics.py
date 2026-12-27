"""Bounded recurrent surrogate for packed 4-bit periodic sequences."""

from math import isfinite
from random import Random

TICK_BUDGETS = (1, 4, 16, 64, 256, 1024)
CONTEXT_SYMBOLS = 32
MAX_PERIOD = 16
_PRIOR_WEIGHT = 1.0
_NOISE_RETENTION = 0.75


class Medium:
    """Propose continuations from a rolling window of verified observations.

    Model size is zero trained parameters and four fixed settings (context
    length, maximum lag, score prior weight, and noise retention). The seed
    controls only noise. Construct a fresh instance with the same seed for a
    reset-context draft.
    """

    def __init__(self, seed: int):
        self._seed = seed
        self._committed: tuple[int, ...] = ()

    def draft(self, payload: bytes, k: int, ticks: int, noise: float) -> list[int]:
        """Append a transient suffix to the committed context and draft k IDs.

        Payload represents additional observations in chronological order,
        without overlap with committed IDs or padding. Each byte contributes
        its high nibble and then its low nibble. An empty payload uses only the
        committed context. Submit each verified ID once, through commit().
        """
        if k < 0 or ticks < 0:
            raise ValueError("k and ticks must be nonnegative")
        if not isfinite(noise) or noise < 0:
            raise ValueError("noise must be finite and nonnegative")
        if k == 0:
            return []

        # One write creates a bounded, immutable snapshot for all the ticks.
        suffix = tuple(
            symbol
            for byte in payload[-(CONTEXT_SYMBOLS // 2) :]
            for symbol in (byte >> 4, byte & 0x0F)
        )
        context = (self._committed + suffix)[-CONTEXT_SYMBOLS:]
        votes = [0] * MAX_PERIOD
        comparisons = [0] * MAX_PERIOD
        perturbation = [0.0] * MAX_PERIOD
        rng = Random(self._seed)
        for tick in range(ticks):
            recent = len(context) - 1 - tick
            for index in range(MAX_PERIOD):
                older = recent - (index + 1)
                if older >= 0:
                    votes[index] += 1 if context[recent] == context[older] else -1
                    comparisons[index] += 1
                if noise:
                    # Bounded leaky recurrence. Noise continues after the
                    # finite observation window has been consumed.
                    perturbation[index] = (
                        _NOISE_RETENTION * perturbation[index]
                        + (1.0 - _NOISE_RETENTION) * noise * rng.uniform(-1.0, 1.0)
                    )

        # One final read selects a lag. Exact ties favor the shorter period.
        period = 1
        best = 0.0
        for index, count in enumerate(comparisons):
            if count:
                score = votes[index] / (count + _PRIOR_WEIGHT) + perturbation[index]
                if score > best:
                    period = index + 1
                    best = score
        pattern = context[-period:] or (0,)
        return [pattern[index % len(pattern)] for index in range(k)]

    def commit(self, tokens: list[int]) -> None:
        """Replay actual IDs from the last committed state, even on rejection.

        Pass the verified prefix and any correction in chronological order.
        A draft keeps no speculative state, so a discarded suffix requires
        no rollback call.
        """
        for token in tokens:
            if type(token) is not int or not 0 <= token <= 15:
                raise ValueError("committed IDs must be integers in 0..15")
        recent = tuple(tokens[-CONTEXT_SYMBOLS:])
        self._committed = (self._committed + recent)[-CONTEXT_SYMBOLS:]
