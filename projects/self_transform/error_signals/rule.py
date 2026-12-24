"""G1's gate and its pass or miss, fixed before the run. It reads who was reviewed and who was wrong, and nothing else."""
from functools import lru_cache
from math import comb

import numpy as np

SHARE = .25
FEWEST, GATE = .15, 8  # development: the least share of wrong answers, and the lead over the strongest rival that opens the second half
LEAD = 15  # fresh: how many more wrong answers the new score has to find than the best of the three rivals


@lru_cache(None)
def toss(a, b):
    """The chance that a fair coin gives `a` or more heads in a + b tosses."""
    n = a + b
    return sum(comb(n, k) for k in range(a, n + 1))/2**n if n else 1.


def net(one, two, groups):
    """For each group, how many more wrong answers `one` found than `two`."""
    names, at = np.unique(groups, return_inverse=True)
    return np.bincount(at, one.astype(float) - two.astype(float), len(names))


def reviewed(score, ids, share=SHARE):
    """The answers a reviewer sees: the highest scores, ties by id."""
    score = np.asarray(score, float)
    if not np.isfinite(score).all() or len(set(ids)) != len(ids) or len(ids) != len(score):
        raise ValueError('scores and ids')
    order = sorted(range(len(ids)), key=lambda i: (-score[i], ids[i]))[:round(share*len(ids))]
    out = np.zeros(len(ids), bool)
    out[order] = True
    return out


def against(one, two, wrong, databases, queries):
    """The new score against one rival. `one` and `two` mark whom each side reviews. The coin is tossed once for each key query, not for each answer,
    because the answers to one key query are often wrong together. A query counts for the side that found more of its wrong answers."""
    side = lambda r: dict(found=int((r & wrong).sum()), missed=int((~r & wrong).sum()), false_alarms=int((r & ~wrong).sum()))
    a, b = one & wrong, two & wrong
    by, lead = net(a, b, queries), int(a.sum()) - int(b.sum())
    return dict(new=side(one), rival=side(two), lead=lead, queries_for_new=int((by > 0).sum()), queries_for_rival=int((by < 0).sum()), luck=toss(int((by > 0).sum()), int((by < 0).sum())),
                lead_without_best_database=lead - int(net(a, b, databases).max()))


def strongest(found, first='fitted'):
    """The rival that finds most, `first` if it ties."""
    return max(found, key=lambda k: (found[k], k == first))


def gate(new, rivals, wrong):
    """Development: is the second half worth its cost? `new` and each of `rivals` mark whom they review."""
    found = {k: int((r & wrong).sum()) for k, r in rivals.items()}
    rival, mine = strongest(found), int((new & wrong).sum())
    return dict(rival_is=rival, answers=len(wrong), wrong=int(wrong.sum()), reviewed=int(new.sum()), new_finds=mine, rival_finds=found[rival], lead=mine - found[rival], needed=GATE,
                passed=bool(wrong.mean() >= FEWEST and mine - found[rival] >= GATE))


def claim(new, rivals, wrong, databases, queries):
    """Fresh: the claim itself. The lead is counted against whichever rival finds most here. If two tie, against the one that luck explains better."""
    each = {k: against(new, r, wrong, databases, queries) for k, r in rivals.items()}
    rival = max(each, key=lambda k: (each[k]['rival']['found'], each[k]['luck']))
    got = each[rival]
    return dict(rival_is=rival, answers=len(wrong), wrong=int(wrong.sum()), reviewed=int(new.sum()), needed=LEAD, leads={k: v['lead'] for k, v in each.items()}, **got,
                passed=got['lead'] >= LEAD and got['luck'] <= .05 and got['lead_without_best_database'] > 0)
