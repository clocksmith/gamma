"""G3-SCREEN.md's table: what a test of chosen lessons can see. Simulated, with no model and no case of the test. Needs numpy. usage: g3_power.py

The chosen lessons meet 1B's seven rivals on the same messages: six ways to fill the same places in the prompt, and no lessons at all.
Right of 32 at once, from RESULT.md: 13 with solved messages, 7 with the short rules alone. The six rivals are truly level here, which favors the new way.
Two answers to one message can agree more often than chance. Two measured pairs give the range: `none`, and `strong`, where two prompts of 13 are both right on 9 of 32, as short_shown and rules_shown were.
"""
from statistics import NormalDist

import numpy as np

WITH, WITHOUT, RIVALS, ROUNDS = 13/32, 7/32, 6, 4000
GAINS, MINUTES = (0, .10, .15, .20, .30), (5, 11)  # 1C's minutes for 32 answers of one arm at once
point = NormalDist().inv_cdf


def leads(rng, gain, size, tie):
    """The new way's lead over the strongest of the seven, in messages, for ROUNDS made-up tests."""
    edges = np.array([point(WITH + gain), *[point(WITH)]*RIVALS, point(WITHOUT)])
    out = []
    for _ in range(ROUNDS//200):
        ease = rng.standard_normal((200, size, 1))
        right = (np.sqrt(tie)*ease + np.sqrt(1 - tie)*rng.standard_normal((200, size, len(edges))) < edges).sum(1)
        out.append(right[:, 0] - right[:, 1:].max(1))
    return np.concatenate(out)


def strong(rng):
    """The shared part of two answers that makes two prompts of 13 both right on 9 of 32."""
    ease, a, b = rng.standard_normal((3, 400000))
    both = lambda t: np.mean((np.sqrt(t)*ease + np.sqrt(1 - t)*a < point(WITH)) & (np.sqrt(t)*ease + np.sqrt(1 - t)*b < point(WITH)))
    return min((x/100 for x in range(100)), key=lambda t: abs(both(t) - 9/32))


def main():
    rng = np.random.default_rng(3)
    ties = dict(none=0, strong=strong(rng))
    print('shared part, strong:', ties['strong'])
    print('How often the new way passes. The lead is the smallest that seven level rivals let through at most 1 time in 20, with either agreement')
    print('messages lead agreement ' + ' '.join(f'+{g:.0%}'.rjust(5) for g in GAINS) + '  hours for 8 arms')
    for size in (32, 64, 128, 256, 512):
        found = {name: {g: leads(rng, g, size, tie) for g in GAINS} for name, tie in ties.items()}
        lead = next(n for n in range(size) if all(np.mean(f[0] >= n) <= .05 for f in found.values()))
        for name, f in found.items():
            print(f'{size:8} {lead:4} {name:9} ' + ' '.join(f'{np.mean(f[g] >= lead):5.0%}' for g in GAINS) + '  ' + ' to '.join(f'{8*size/32*m/60:.1f}' for m in MINUTES), flush=True)


if __name__ == '__main__':
    main()
