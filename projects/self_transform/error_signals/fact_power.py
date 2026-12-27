"""How often the gate of AUDIT.md's trivia screen, which was never run, opens on made-up scores. usage: fact_power.py > fact_power.txt   (needs numpy)

400 answers in 8 subjects of 50, whose share of wrong answers differs by subject. `ordinary` is the fit of all ordinary numbers. Three single numbers are
weaker and correlate with it. `new` is the same fit with the probe's number, so the two are alike. Bell-shaped scores, no fit is made, and answers are
independent inside a subject, so a real screen sees less.
"""
from statistics import NormalDist

import numpy as np

SUBJECTS, EACH, REVIEWS, RUNS = 8, 50, 100, 4000
FEWEST, ROOM = 80, 15  # wrong answers, and how many more a perfect list would find than the best ordinary ranking
SINGLES = 3
apart = lambda auc: 2**.5*NormalDist().inv_cdf(auc)


def tops(score):
    return np.argsort(np.argsort(-score, 1), 1) < REVIEWS


def run(rng, share, ordinary, new, alike, single=.04):
    """For each made-up screen: the lead over the best ordinary ranking, the least lead without one subject, and whether the floors hold."""
    asked, subject = SUBJECTS*EACH, np.repeat(np.arange(SUBJECTS), EACH)
    hard = np.clip(share + rng.normal(0, .08, (RUNS, SUBJECTS)), .02, .98)[:, subject]
    wrong = rng.random((RUNS, asked)) < hard
    base = rng.standard_normal((RUNS, asked))
    noise = lambda r: r*base + (1 - r*r)**.5*rng.standard_normal((RUNS, asked))
    rivals = [tops(base + apart(ordinary)*wrong)] + [tops(noise(.8) + apart(ordinary - single)*wrong) for _ in range(SINGLES)]
    mine = tops(noise(alike) + apart(new)*wrong)
    found = np.stack([(r & wrong).sum(1) for r in rivals])
    best = np.stack(rivals)[found.argmax(0), np.arange(RUNS)]
    gain = (mine & wrong).astype(int) - (best & wrong)
    by = np.stack([gain[:, subject == s].sum(1) for s in range(SUBJECTS)])
    lead, total = gain.sum(1), wrong.sum(1)
    floors = (total >= FEWEST) & (np.minimum(total, REVIEWS) - found.max(0) >= ROOM)
    return lead, (lead - by).min(0), floors, found.max(0)


if __name__ == '__main__':
    rng = np.random.default_rng(11)
    print('SIMULATION. Made-up scores.')
    print('wrong | AUC ordinary | AUC new | alike | too little supply | best ordinary finds | mean lead | opens at a lead of 4 | 5 | 6 | 7 | 8 | 10')
    for share in (.25, .35, .45):
        for ordinary in (.72, .80):
            for more in (0, .02, .04, .08):
                for alike in (.8, .95):
                    lead, least, floors, finds = run(rng, share, ordinary, ordinary + more, alike)
                    opens = [np.mean(floors & (lead >= k) & (least > 0)) for k in (4, 5, 6, 7, 8, 10)]
                    print(f'{share:.0%} | {ordinary:.2f} | {ordinary + more:.2f} | {alike} | {1 - floors.mean():.0%} | {finds.mean():.0f} | {lead.mean():+.1f} | ' + ' | '.join(f'{o:.1%}' for o in opens))
