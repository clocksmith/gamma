"""How large a gain can G1 see? Planted differences, counted by the plan's own rule. No model and no real answers.

The sizes are the draw's own. Each answer is wrong with chance `rate`, which varies by database. A few of the wrong ones fail or return nothing,
and every score finds those. On the others each score is normal with the AUC asked for. All scores share `same` of their noise, and answers to one
key query share `twin` of all noise. There are eleven rivals: the three fits and the two best single signals have the rival's AUC, six more single
signals .05 less. On the development answers the strongest of the eleven is the rival. On the fresh ones it is the best of three, as in rule.py.
usage: python3 power.py
"""
import numpy as np
from scipy.stats import norm

from rule import GATE, LEAD, SHARE, claim, gate

EACH = [13]*3 + [14]*5 + [15] + [16]*7 + [17]*3 + [18]*6 + [19, 20, 20, 21, 21, 22, 22] + [24]*4  # key queries in one part, by database
SECOND, DEAD, DRAWS = .913, .04, 1000
FITS, LESS = ('fitted', 'words', 'scores and past', 'single 1', 'single 2'), tuple(f'single {n}' for n in range(3, 9))


def draw(rng, rate, old, new, same, twin, each):
    queries = sum(each)
    base = np.r_[np.arange(queries), np.flatnonzero(rng.random(queries) < SECOND)]
    where = np.repeat(np.arange(len(each)), each)[base]
    hard = norm.ppf(rate)*np.sqrt(1.15) + rng.normal(0, np.sqrt(.15), len(each))[where]
    noise = lambda: np.sqrt(twin)*rng.normal(size=queries)[base] + np.sqrt(1 - twin)*rng.normal(size=len(base))
    wrong, shared, dead = noise() < hard, noise(), 0
    dead = wrong & (rng.random(len(base)) < DEAD/rate)
    n = round(SHARE*len(base))

    def picked(auc):
        score = np.sqrt(2)*norm.ppf(auc)*wrong + np.sqrt(same)*shared + np.sqrt(1 - same)*noise() + 1e6*dead
        out = np.zeros(len(base), bool)
        out[np.argpartition(-score, n)[:n]] = True
        return out
    return picked(new), {k: picked(old) for k in FITS} | {k: picked(old - .05) for k in LESS}, wrong, where, base


def trial(rng, *how):
    new, rivals, wrong, *_ = draw(rng, *how)
    first = gate(new, rivals, wrong)
    new, rivals, wrong, where, base = draw(rng, *how)
    last = claim(new, {k: rivals[k] for k in dict.fromkeys((first['rival_is'], 'fitted', 'words'))}, wrong, where, base)
    return first['lead'], first['passed'], last['rival']['found'], last['lead'], last['passed'], first['passed'] and last['passed'], len(wrong), int(wrong.sum())


def main(each=EACH):
    rng = np.random.default_rng(20261224)
    print(f'the gate needs a lead of {GATE}, the fresh test {LEAD}')
    print('wrong  AUC rival  new   shared twins | questions wrong | gate: lead  opens | fresh: rival finds  lead (middle 95%)  passes | both')
    for how in ((.28, .70, .70, .7, .5), (.28, .70, .72, .7, .5), (.28, .70, .74, .7, .5), (.28, .70, .76, .7, .5), (.28, .70, .78, .7, .5), (.28, .70, .80, .7, .5), (.28, .75, .75, .7, .5), (.28, .75, .79, .7, .5),
                (.28, .75, .81, .7, .5), (.28, .70, .70, .5, .5), (.28, .70, .76, .5, .5), (.28, .70, .76, .9, .5), (.28, .70, .70, .7, .9), (.28, .70, .76, .7, .9), (.20, .70, .76, .7, .5), (.40, .70, .76, .7, .5)):
        g, opens, finds, lead, ok, both, size, wrong = map(np.array, zip(*(trial(rng, *how, each) for _ in range(DRAWS))))
        print(f'{how[0]:.2f}   {how[1]:.2f}      {how[2]:.2f}  {how[3]:.1f}    {how[4]:.1f}   | {size.mean():6.0f}   {wrong.mean():5.0f}  |     {g.mean():+6.1f}  {opens.mean():5.1%} |       {finds.mean():6.0f}      {lead.mean():+6.1f} ({np.percentile(lead, 2.5):+.0f} to {np.percentile(lead, 97.5):+.0f})'
              f'   {ok.mean():6.1%} | {both.mean():6.1%}')


if __name__ == '__main__':
    main()
