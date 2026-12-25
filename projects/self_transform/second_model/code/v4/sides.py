"""Who answers what, on which side, and the rule. The simulation (odds.py) and the reader (read_gemma.py) both use this file, so they cannot differ.

Inkling and Gemma have both answered every request, and both answers are marked. What is not measured yet is the third, dearer model that decides
doubtful requests: Qwen3.8 27B after a thought. Nor are Inkling's own thoughts. Their rates are assumptions, fixed here.
Every rival gets the tokens or the seconds that the new side spends on Gemma, whichever buys more. The reader takes both from the run's receipt. The
simulation takes the plan's: as many tokens as Inkling's answers have, and SECONDS. A rival may spend all of that, but needn't: past some length a list
does harm, because the decider spoils more than it mends. So a rival stops where its list does best. Otherwise a dearer Gemma would make rivals weaker.
"""
from pathlib import Path
import sys

import numpy as np

sys.path.append(str(Path(__file__).resolve().parents[1]/'v2'))
import costs as c  # noqa: E402

SHARE, AHEAD = .25, 30  # the quarter that goes to the decider; the lead in right answers of 1,217 that opens the way: from there on a later test of 20 hours passes more often than not (odds.py)
DECIDER = c.DENSE_THINKS
SECONDS = 3.1  # for one Gemma call on Orin: published speeds, 1,300 tokens read at 690 a second and 36 written at 31. The practice run measures it
# How often the decider is right, and how often Inkling is after a thought, if (Inkling, Gemma) were right at once. odds.py prints them from the
# shared hardness. Together they are the rates of versions 2 and 3: the decider mends 60% and spoils 10% of Inkling's answers, a thought 30% and 7%
DECIDES = {(1, 1): .93, (1, 0): .74, (0, 1): .74, (0, 0): .47}
THINKS = {(1, 1): .94, (1, 0): .87, (0, 1): .36, (0, 0): .25}
NEW = 'the likelier of two answers, and the decider where that is doubtful'
OUTSIDE = 'Gemma asks the decider by its own doubts, without Inkling'


def top(score, k):
    out = np.zeros(len(score), bool)
    out[np.argsort(-score, kind='stable')[:max(0, int(k))]] = True
    return out


def sizes(n, databases, gemma=None, share=SHARE):
    """How many requests each side may send out or think about. `gemma` is what its answers cost, (tokens, seconds), if that is measured."""
    k, opening = round(share*n), databases*c.OPENING
    one = c.QUESTION + c.QUERY
    gemma = gemma or (n*one + c.CHEAP*opening, n*SECONDS)
    inkling = n*(one + c.VOTE) + c.CHEAP*opening, n*(one + c.VOTE)*c.STEP + c.TOGETHER*opening
    call, thought = (DECIDER.tokens, DECIDER.seconds), (c.QUESTION + c.WRITTEN, (c.QUESTION + c.WRITTEN)*c.STEP)
    most = lambda *price: min(n, int(max(price)))
    more = lambda extra: most(*(k + e/x for e, x in zip(extra, call)))
    return dict(k=k, longer=more(gemma), below=most(*(e/x for e, x in zip(gemma, thought))), thinks=most(*((k*a + e)/x for a, e, x in zip(call, gemma, thought))), without_inkling=more(inkling))


def rate(table, q):
    return np.select([(q['inkling'] == a) & (q['gemma'] == b) for a, b in table], list(table.values()))


def lengths(q, databases, gemma=None, decides=DECIDES, thinks=THINKS):
    """How long each rival's list is: what does best on these answers, up to what it may spend. That favours the rivals a little."""
    s = sizes(len(q['words']), databases, gemma)

    def best(score, stands, table, most, after=0):
        gain = (rate(table, q) - stands)[np.argsort(-score, kind='stable')][after:after + most]
        return int(np.argmax(np.cumsum([0., *gain])))
    return dict(k=s['k'], longer=best(q['words'], q['inkling'], decides, s['longer']), below=best(q['words'], q['inkling'], thinks, s['below'], s['k']), thinks=best(q['words'], q['inkling'], thinks, s['thinks']),
                thinks_new_list=best(q['new_list'], q['inkling'], thinks, s['thinks']), without_inkling=best(q['own'], q['gemma'], decides, s['without_inkling']))


def takes(q):
    """Where the likelier of the two answers is Gemma's."""
    return (q['p_gemma'] < q['p']) & ~q['gemma_dead']


def sides(q, s):
    """For each side: is the answer that stands there right, who goes to the decider, who gets a thought. `q` holds arrays:
    inkling, gemma (right or not), dead, gemma_dead, differ, words, new_list, own (doubts), p and p_gemma (chances of being wrong). `s` is from `lengths`."""
    n, no = len(q['words']), np.zeros(len(q['words']), bool)
    first = top(q['words'], s['k'])
    lives = lambda other: np.where(other & ~q['gemma_dead'], q['gemma'], q['inkling'])
    likelier = lives(takes(q))
    doubt = np.where(takes(q), q['p_gemma'], q['p']) + 1e6*(q['dead'] & q['gemma_dead'])
    return {
        NEW: (likelier, top(doubt, s['k']), no),
        'stay with Inkling': (q['inkling'], no, no),
        'Gemma alone': (q['gemma'], no, no),
        'Gemma wherever the two differ': (lives(q['differ']), no, no),
        "Gemma where Inkling's query fails": (lives(q['dead']), no, no),
        'the likelier of the two, and nobody else': (likelier, no, no),
        'words asks the decider as often': (q['inkling'], first, no),
        'words asks the decider more often': (q['inkling'], top(q['words'], s['longer']), no),
        'words asks as often, then Inkling thinks': (q['inkling'], first, top(q['words'], s['k'] + s['below']) & ~first),
        'Inkling thinks, by words': (q['inkling'], no, top(q['words'], s['thinks'])),
        'Inkling thinks, by the new list': (q['inkling'], no, top(q['new_list'], s['thinks_new_list'])),
        OUTSIDE: (q['gemma'], top(q['own'], s['without_inkling']), no)}


def expected(side, q, decides=DECIDES, thinks=THINKS):
    """Right answers of a side if the decider and the thoughts have the assumed rates."""
    stands, asks, thought = side
    return float(np.where(asks, rate(decides, q), np.where(thought, rate(thinks, q), stands)).sum())


def verdict(q, databases, decides=DECIDES, thinks=THINKS, ahead=AHEAD, gemma=None):
    """The rule: the new side's expected right answers against every rival's."""
    s = lengths(q, databases, gemma, decides, thinks)
    right = {k: expected(v, q, decides, thinks) for k, v in sides(q, s).items()}
    leads = {k: right[NEW] - v for k, v in right.items() if k != NEW}
    nearest = min(leads, key=leads.get)
    return dict(nearest_rival=nearest, lead=round(leads[nearest], 1), needed=ahead, opens=bool(leads[nearest] >= ahead), asks=s, leads={k: round(v, 1) for k, v in leads.items()}, right={k: round(v, 1) for k, v in right.items()})
