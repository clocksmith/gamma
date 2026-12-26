"""Reference arithmetic for PREFILL.md. No device, model weights or simulated chemistry."""
import math

PAIRS = 64
SLOTS = 4
DIGITS = 3
RADIX = 64


def encode(hidden, taps):
    """One (index, center, positive span) per pair. Even pairs occupy the high nibble."""
    if len(taps) != PAIRS:
        raise ValueError("expected 64 fixed taps")
    codes = []
    selected = set()
    for index, center, span in taps:
        if type(index) is not int or not 0 <= index < len(hidden):
            raise ValueError("invalid hidden coordinate")
        if index in selected:
            raise ValueError("repeated hidden coordinate")
        selected.add(index)
        if span <= 0 or not all(map(math.isfinite, (hidden[index], center, span))):
            raise ValueError("invalid input or calibration")
        signed = (hidden[index] - center) / span
        codes.append(7 + round(7 * max(-1, min(1, signed))))
    return bytes((a << 4) | b for a, b in zip(codes[::2], codes[1::2]))


def drive(packet):
    """Return integer drive levels for the two halves of each address."""
    if not isinstance(packet, bytes) or len(packet) != PAIRS // 2:
        raise ValueError("invalid write payload")
    codes = [q for byte in packet for q in (byte >> 4, byte & 15)]
    if 15 in codes:
        raise ValueError("reserved drive level")
    return [(q, 14 - q) for q in codes]


def observe(frame):
    """Log transmission contrast, plus spot first, with dark and white references."""
    if not isinstance(frame, bytes) or len(frame) != 2 + 2 * PAIRS:
        raise ValueError("invalid measurement payload")
    dark, white = frame[:2]
    if dark >= white or not all(dark < level < white for level in frame[2:]):
        raise ValueError("invalid reference or out-of-range transmission")
    return [math.log((minus - dark) / (plus - dark))
            for plus, minus in zip(frame[2::2], frame[3::2])]


def _valid_id(token, vocab):
    return type(token) is int and 0 <= token < vocab


def propose(features, heads, vocab):
    """Read one four-ID block. Heads are indexed by slot, digit, class, then [bias, weights...]."""
    if type(vocab) is not int or not 1 <= vocab <= RADIX ** DIGITS:
        raise ValueError("unsupported vocabulary")
    if len(features) != PAIRS or not all(map(math.isfinite, features)) or len(heads) != SLOTS:
        raise ValueError("bad features or slot count")
    result = []
    for slot in heads:
        if len(slot) != DIGITS:
            raise ValueError("bad digit count")
        token = 0
        for place, classes in enumerate(slot):
            if len(classes) != RADIX:
                raise ValueError("bad class count")
            scores = []
            for row in classes:
                if len(row) != PAIRS + 1:
                    raise ValueError("bad readout shape")
                score = row[0] + sum(x * w for x, w in zip(features, row[1:]))
                if not math.isfinite(score):
                    raise ValueError("non-finite score")
                scores.append(score)
            token += scores.index(max(scores)) * RADIX ** place
        if not _valid_id(token, vocab):
            return ()  # Abstain on the whole block. Never remap an invalid ID.
        result.append(token)
    return tuple(result)


def settle(proposal, target, vocab, stops=(), remaining=SLOTS + 1):
    """Return (new output IDs, matched draft count, number of verifier input rows to retain).

    Target contains greedy decisions on [anchor, *proposal]. The caller owns
    position limits, stop strings, cancellation, state restoration and replay.
    """
    if not 1 <= len(proposal) <= SLOTS or len(target) != len(proposal) + 1:
        raise ValueError("wrong number of verification rows")
    if type(remaining) is not int or remaining < 1 or type(vocab) is not int or vocab < 1:
        raise ValueError("invalid budget or vocabulary")
    if not all(_valid_id(token, vocab) for token in (*proposal, *target, *stops)):
        raise ValueError("invalid token ID")
    accepted = 0
    for i, token in enumerate(target):
        match = i < len(proposal) and token == proposal[i]
        accepted += int(match)
        if not match or token in stops or i + 1 == remaining:
            return tuple(target[:i + 1]), accepted, i + 1
