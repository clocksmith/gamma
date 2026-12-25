"""What every step costs in tokens and in seconds, and how many new questions five hours hold. No model, no real answer. usage: python3 costs.py

Speeds are measured ones from published records, all on Jupiter's CPU beside other work:
  Inkling: G1's finished round (error_signals/RESULT.md): 37,203 tokens written, 21,581 read one at a time and 27,991 for the Yes or No on 1,217
  questions, 43,795 of shared text on 36 databases, 4.4 hours. ROUND2.md gives the seconds of tokens read together.
  Qwen: the timings that llama.cpp wrote for 480 calls in helper_screen/evidence/run/*/calls.jsonl. The seconds of a written token come from the
  thoughts. The answers there had 2 or 3 tokens, and the first one is not timed, so they would make writing look cheaper than it is.
Lengths: the same round for a question, a query, a vote and an opening, and SQL round 1 for a thought (296 written, the query
included). A Qwen thought is as long as in helper_screen. On SQL it may be longer, which makes everything here worse.
"""
from dataclasses import dataclass

STEP, TOGETHER = .17, .024      # Inkling's seconds for a token written or read alone, and for one read together with others
QUESTION, QUERY, VOTE, OPENING = 18, 31, 23, 1217
WRITTEN = 296                   # what Inkling writes when it may think: thought and query
CHEAP = 1/7                     # tokens: one read together with others counts a seventh of one written (ROUND2.md)
RUN = .05                       # seconds to run a query and see whether it fails or returns nothing: a guess, since no record gives it
LOAD, HOURS = 360, 5            # seconds to check and load a model, and the most hours of one round
A_DATABASE = 13                 # new questions on one database. Suby's count: 77 open databases have that many key queries


@dataclass(frozen=True)
class Helper:
    name: str
    reads: float    # seconds a token
    writes: float
    thought: int    # tokens

    @property
    def tokens(self):
        return QUESTION + self.thought + QUERY

    @property
    def seconds(self):
        return QUESTION*self.reads + (self.thought + QUERY)*self.writes


FAST = Helper('Qwen3.6 35B A3B at once', .0121, .0880, 0)
FAST_THINKS = Helper('Qwen3.6 35B A3B after a thought', .0221, .0880, 399)
DENSE = Helper('Qwen3.8 27B at once', .0379, .2205, 0)
DENSE_THINKS = Helper('Qwen3.8 27B after a thought', .0263, .2205, 205)
HELPERS = (FAST, FAST_THINKS, DENSE, DENSE_THINKS)


def cost(questions, databases, calls=0, helper=None, readings=0, thoughts=0, first=True, vote=True):
    """The whole price of one way to serve all requests, as (tokens, seconds). A database's opening is read once by each model that needs it, and once
    more by Inkling if it reads replies, because the two models are never in memory together. Ordinary confidence, the score `words`, needs the vote and
    a run of each query."""
    inkling = questions*(QUESTION + QUERY + VOTE*vote)*first + readings*(QUESTION + QUERY + VOTE) + thoughts*(QUESTION + WRITTEN)
    openings = databases*OPENING*(first + bool(readings))
    out = calls*helper.tokens if helper else 0
    tables = databases*OPENING*bool(calls)
    return inkling + out + CHEAP*(openings + tables), inkling*STEP + openings*TOGETHER + RUN*(questions*vote*first + calls) + (calls*helper.seconds + tables*helper.reads if helper else 0)


def new_side(questions, databases, share, helper, differ):
    return cost(questions, databases, round(share*questions), helper, round(share*differ*questions))


def thoughts(questions, databases, budget):
    """How many thoughts the local rival gets: for the same tokens, and for the same seconds."""
    base, one = cost(questions, databases), (QUESTION + WRITTEN, (QUESTION + WRITTEN)*STEP)
    return tuple(min(questions, int((b - a)/c)) for a, b, c in zip(base, budget, one))


def paid(questions, databases, helper, budget):
    """Sending requests straight to the helper, without asking Inkling first. The share that the budget pays for, by tokens and by seconds. The rest get
    Inkling's answer without a vote. 1 means that it pays for everything."""
    alone, home = cost(questions, databases, questions, helper, first=False), cost(questions, databases, vote=False)
    return tuple(min(1., max(0., (b - h)/(a - h))) if a > h else 1. for a, h, b in zip(alone, home, budget))


def round_hours(questions, share, helper, differ, sample=0, a_database=A_DATABASE):
    """One fresh round: Inkling writes and votes, the helper answers the list and a random sample of the rest, Inkling reads, Inkling thinks."""
    places = max(1, round(questions/a_database))
    budget = new_side(questions, places, share, helper, differ)
    most = max(thoughts(questions, places, budget))
    seconds = budget[1] + sample*helper.seconds + most*(QUESTION + WRITTEN)*STEP + 3*LOAD
    return seconds/3600, dict(databases=places, calls=round(share*questions) + sample, readings=round(share*differ*questions), thoughts=most)


def most_questions(share, helper, differ, sample=0, hours=HOURS):
    n = 13
    while n < 1001 and round_hours(n + 13, share, helper, differ, sample)[0] <= hours:
        n += 13
    return n


def pilot_hours(helper, questions, databases):
    """The helper answers and Inkling thinks. Both read every database's opening."""
    return (questions*(helper.seconds + (QUESTION + WRITTEN)*STEP) + databases*OPENING*(helper.reads + TOGETHER) + 2*LOAD)/3600


def development_hours(helper, questions, databases, share, differ):
    """The round before the fresh one, on answers of G1 that exist already: without and with the local thoughts."""
    budget, home = new_side(questions, databases, share, helper, differ), cost(questions, databases)
    calls = budget[1] - home[1] + 2*LOAD
    return calls/3600, (calls + max(thoughts(questions, databases, budget))*(QUESTION + WRITTEN)*STEP + LOAD)/3600


def main(share=.25, differ=.5):
    print(f'One call without its opening, against Inkling at once ({QUESTION + QUERY} tokens, {(QUESTION + QUERY)*STEP:.1f} s) and after a thought ({QUESTION + WRITTEN} tokens, {(QUESTION + WRITTEN)*STEP:.0f} s)')
    for h in HELPERS:
        budget, alone = new_side(1001, 77, share, h, differ), cost(1001, 77, 1001, h, first=False)
        print(f'  {h.name:32s} {h.tokens:4d} tokens {h.seconds:5.1f} s | sending everything costs {alone[0]/budget[0]:.2f} of the new side\'s tokens and {alone[1]/budget[1]:.2f} of its seconds'
              f' | the budget pays for {paid(1001, 77, h, budget)[0]:.0%} and {paid(1001, 77, h, budget)[1]:.0%} of all')
    print(f'\nThe most new questions in {HOURS} hours, {share:.0%} sent out, with 30 calls outside the list')
    for h in HELPERS:
        n = most_questions(share, h, differ, 30)
        time, count = round_hours(n, share, h, differ, 30)
        print(f'  {h.name:32s} {n:4d} questions, {time:.1f} hours: {count}')

    print('\nThe pilot, 36 doubtful questions on 9 databases')
    for h in HELPERS:
        print(f'  {h.name:32s} {pilot_hours(h, 36, 9):.2f} hours')

    print("\nThe development round on G1's answers: hours before any thought, and with the thoughts")
    for h in HELPERS:
        print(f'  {h.name:32s}', ', '.join('{} questions {:.1f} and {:.1f}'.format(n, *development_hours(h, n, d, share, differ)) for n, d in ((1217, 36), (608, 18))))


if __name__ == '__main__':
    main()
