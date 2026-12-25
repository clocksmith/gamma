"""Which lead opens the way, and how often does the first stop open? No model, no real answer. usage: python3 -B odds.py

Every question has one hardness that all models share. OVERLAP says how closely two models' mistakes go together behind their yes and no. So
Gemma's accuracy and the overlap together fix how often it repairs and how often it spoils. The decider mends 60% and spoils 10% of Inkling's answers,
as assumed in versions 2 and 3, which fits an overlap of .57. Counts of Inkling's are G1's: 349 of 1,217 wrong, 85 of them dead. The made-up
confidence finds what `words` finds, 214 in one list. Gemma's own doubts are made about as good as Inkling's log-probability was.
"""
import numpy as np
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold

import sides as s  # first, because it names the folder of version 2
import costs as c
from g2_rule import LEAD, LUCK, toss

ANSWERS, WRONG, DEAD, DATABASES = 1217, 349, 85, 36
AUC, AUC_GEMMA, HARD = .81, .78, .2  # of the doubts, on queries that run; how much of the hardness lies in the database
DECIDER, THOUGHT, WITH_DECIDER, TIED = .186, .251, .57, .874  # wrong: the 27B, and Inkling after a thought. How closely each goes with Inkling's first answer
FORECAST = (.75, .60, .50)  # Gemma's accuracy, overlap, and how often two wrong queries return the same rows
SETTINGS = (FORECAST, (.65, .60, .50), (.70, .60, .50), (.80, .60, .50), (.85, .60, .50), (.90, .60, .50), (.70, .45, .35), (.75, .45, .35), (.80, .45, .35), (.85, .45, .35))
HOURS_10, HOURS_20 = 416, 832  # new questions, 13 on a database


def places(rng):
    k = np.clip(np.round(rng.normal(ANSWERS/DATABASES, 8, DATABASES)), 16, 48).astype(int)
    return np.concatenate([np.repeat(np.arange(DATABASES), k), rng.integers(0, DATABASES, max(0, ANSWERS - k.sum()))])[:ANSWERS]


def draw(rng, where, accuracy, overlap, same):
    n, noise = len(where), lambda: rng.normal(size=len(where))
    hard = np.sqrt(HARD)*rng.normal(size=where.max() + 1)[where] + np.sqrt(1 - HARD)*noise()
    inkling = np.sqrt(max(overlap, WITH_DECIDER))  # how closely Inkling follows the shared hardness
    model = lambda wrong, load: load*hard + np.sqrt(1 - load**2)*noise() < norm.ppf(wrong)
    first = inkling*hard + np.sqrt(1 - inkling**2)*noise()
    i, g, d = first < norm.ppf(WRONG/ANSWERS), model(1 - accuracy, overlap/inkling), model(DECIDER, WITH_DECIDER/inkling)
    t = TIED*first + np.sqrt(1 - TIED**2)*noise() < norm.ppf(THOUGHT)
    dead, gone = i & (rng.random(n) < DEAD/WRONG), g & (rng.random(n) < .2)
    differ = (i != g) | (i & g & (rng.random(n) > same)) | dead | gone
    doubt, own = (np.sqrt(2)*norm.ppf(a)*bad + noise() for a, bad in ((AUC, i), (AUC_GEMMA, g)))
    return dict(inkling=~i, gemma=~g, decider=~d, thought=~t, dead=dead, gemma_dead=gone, differ=differ, words=doubt + 1e6*dead, own=own + 1e6*gone, x=np.c_[doubt, differ, own, gone])


def scored(q, old=None, where=None):
    """Adds the chances of being wrong: from the answers `old`, or from folds that leave out the scored answer's database."""
    n = len(q['words'])
    parts = [(np.arange(len(old['words'])), np.arange(n))] if old else list(GroupKFold(10).split(where, groups=where))
    old = old or q
    for name, right, dead in (('p', 'inkling', 'dead'), ('p_gemma', 'gemma', 'gemma_dead')):
        q[name] = np.empty(n)
        for a, b in parts:
            a = a[~old[dead][a]]
            q[name][b] = LogisticRegression().fit(old['x'][a], ~old[right][a]).predict_proba(q['x'][b])[:, 1]
        q[name][q[dead]] = 1
    q['new_list'] = q['p'] + 1e6*q['dead']
    return q


def first_stop(rng, *setting):
    where = places(rng)
    q = scored(draw(rng, where, *setting), where=where)
    find = lambda x: int((s.top(x, 304) & ~q['inkling']).sum()*WRONG/(~q['inkling']).sum())
    return s.verdict(q, DATABASES), find(q['new_list']) - find(q['words'])


def later(rng, n, *setting):
    """One later test. True for each rival that the new side beats, by the rule of version 2: 5 ahead, a coin, and not by one database."""
    where = np.arange(n)//c.A_DATABASE
    old = draw(rng, places(rng), *setting)
    q, old, most = scored(draw(rng, where, *setting), old=old), scored(old, old=old), s.sizes(n, where.max() + 1)
    asks = {k: min(most[k.replace('_new_list', '')], round(v*n/ANSWERS)) for k, v in s.lengths(old, DATABASES).items()}  # every list's length was fixed on the older answers
    right = {k: np.where(asks, q['decider'], np.where(thinks, q['thought'], stands)) for k, (stands, asks, thinks) in s.sides(q, asks).items()}
    new, beats = right.pop(s.NEW), {}
    for k, r in right.items():
        won, lost = int((new & ~r).sum()), int((r & ~new).sum())
        beats[k] = won - lost >= LEAD and toss(won, lost) <= LUCK and won - lost > np.bincount(where, new.astype(float) - r).max()
    return beats


def hours(rng, n, setting=FORECAST):
    """The later test on Jupiter: Inkling's answers, and every call of the decider and every thought that some side needs."""
    where = np.arange(n)//c.A_DATABASE
    q = scored(draw(rng, where, *setting), old=draw(rng, places(rng), *setting))
    lists = s.sides(q, s.lengths(q, where.max() + 1)).values()
    calls, thoughts = (np.any([x[k] for x in lists], axis=0).sum() for k in (1, 2))
    return (n*(c.QUESTION + c.QUERY + c.VOTE)*c.STEP + (where.max() + 1)*c.OPENING*(c.TOGETHER + s.DECIDER.reads) + calls*s.DECIDER.seconds + thoughts*(c.QUESTION + c.WRITTEN)*c.STEP + 2*c.LOAD)/3600


def rates(rng, setting=FORECAST, n=400_000):
    q = draw(rng, np.arange(n)//13, *setting)
    cell = lambda a, b: (q['inkling'] == a) & (q['gemma'] == b)
    return {name: {(a, b): round(float(q[name][cell(a, b)].mean()), 2) for a in (1, 0) for b in (1, 0)} for name in ('decider', 'thought')}


def main(draws=300, many=3000):
    rng = np.random.default_rng(1)
    print('SIMULATION.', 'Right, if (Inkling, Gemma) were right:', rates(rng))
    print('What each side may ask on 1,217, at most:', s.sizes(ANSWERS, DATABASES))
    all_but = lambda b: all(v for k, v in b.items() if k != s.OUTSIDE)
    print('\nGemma right, overlap, same wrong rows | repairs spoils | lead in finding wrong answers of Inkling | expected lead in right answers, nearest rival | opens | later test passes with 416 and 832 questions | the same without the rival that leaves out Inkling')
    for setting in SETTINGS:
        got = [first_stop(rng, *setting) for _ in range(draws)]
        test = [[later(rng, n, *setting) for _ in range(draws)] for n in (HOURS_10, HOURS_20)]
        q, near = draw(rng, np.arange(200_000)//13, *setting), [v['nearest_rival'] for v, _ in got]
        mean = lambda x: np.mean(list(x))
        print('  {:.2f} {:.2f} {:.2f} | {:4.0%} {:4.0%} | {:4.0f} | {:5.1f} {:60s} | {:4.0%} | {:4.0%} {:4.0%} | {:4.0%} {:4.0%}'.format(*setting, mean(q['gemma'][~q['inkling']]), mean(~q['gemma'][q['inkling']]), mean(x for _, x in got), mean(v['lead'] for v, _ in got),
              max(set(near), key=near.count), mean(v['opens'] for v, _ in got), *(mean(all(b.values()) for b in t) for t in test), *(mean(all_but(b) for b in t) for t in test)))

    print('\nTurned round: settings drawn evenly. How often does the later test pass, by what the first stop shows?')
    for title, count, *spans in (('any helper: accuracy 60 to 90%, overlap .35 to .7, same wrong rows 30 to 70%', many, (.6, .9), (.35, .7), (.3, .7)), ('a kind world: accuracy 68 to 84%, overlap .25 to .45, same wrong rows 20 to 50%', many//2, (.68, .84), (.25, .45), (.2, .5))):
        chosen = [tuple(rng.uniform(*x) for x in spans) for _ in range(count)]
        stop = [first_stop(rng, *x) for x in chosen]
        lead, found = np.array([v['lead'] for v, _ in stop]), np.array([x for _, x in stop])
        passed = [np.array([all(later(rng, n, *x).values()) for x in chosen]) for n in (HOURS_10, HOURS_20)]
        print(f' {title}. {count} settings')
        for name, x, cuts in (('lead in finding wrong answers of Inkling', found, (-99, 15, 30, 45, 60, 75, 199)), ('expected lead in right answers', lead, (-99, 0, 10, 20, 25, 30, 99))):
            print('  ', name)
            for a, b in zip(cuts, cuts[1:]):
                here = (x >= a) & (x < b)
                print(f'    {a:4d} to {b:4d}: {here.sum():5d} settings, passes ' + ' and '.join(f'{p[here].mean():4.0%}' if here.sum() > 9 else '   -' for p in passed))
    print(f'\nHours on Jupiter for the later test: {hours(rng, HOURS_10):.0f} with 416 questions, {hours(rng, HOURS_20):.0f} with 832')


if __name__ == '__main__':
    main()
