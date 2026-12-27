"""Sums for a pilot of twelve made-up code changes that isn't run: ../NOT_RUN.md. usage: pilot.py

A thought gets a fixed length: the runner closes it there and counts the answer. The gates: the three launches take 45 minutes or less with every limit
reached, and with the thought at least 4 replies are right, at least 3 are silent misses in 3 families, the net lead over the replies at once is at least 2, and one
silent miss costs 4 minutes or less. That price is the launch with the thought alone, loading included. Requests are independent here, and so are the two replies to one. No answer is cut.
"""
from collections import defaultdict
from math import comb

COUNT, LOAD, READ, FORMAT = 12, 150, .053, 6  # requests, seconds for loading and checks, seconds a token read, and at most this many marks around thought and answer
WRITES = .172, .25  # seconds a token written: the slow end of earlier runs with 12 side by side, and the first run of the ten with six
FORMS = {'whole functions': (400, 165, 100), 'the changed expression alone': (400, 32, 32)}  # the limits of a request and an answer, and a usual answer
SCENES = {'finished thoughts of the ten': (0, 2/3, 1/3), 'the same, 3 in 10 right at once': (.3, 2/3, 1/3), 'half right, half silent': (.3, .5, .5), 'no help': (.5, .5, .45), 'no help and hard': (.3, .3, .6)}


def launch(write, request, thought, answer):
    return LOAD + COUNT*(request*READ + (thought + answer + FORMAT)*write)


def longest(write, request, limit, usual):
    """The longest thought that fits all three launches into 45 minutes at their limits, and the longest at which 3, 4 or 5 silent misses pay for its launch. 0 if none does."""
    room = lambda seconds: max(0, int(seconds/COUNT/write))
    return room(45*60 - 3*launch(write, request, 0, limit)), *(room(240*n - launch(write, request, 0, usual)) for n in (3, 4, 5))


def passes(scene, least):
    """The twelve are four families of three, and three families have to hold a silent miss."""
    once, right, silent = scene
    ways = {(0, 0, 0): 1.}
    for _ in range(4):
        more = defaultdict(float)
        for (a, b, c), p in ways.items():
            for x in range(4):
                for y in range(4 - x):
                    more[a + x, b + y, c + (y > 0)] += p*comb(3, x)*comb(3 - x, y)*right**x*silent**y*max(0, 1 - right - silent)**(3 - x - y)
        ways = more
    return sum(p*sum(comb(COUNT, k)*once**k*(1 - once)**(COUNT - k) for k in range(a - 1)) for (a, b, c), p in ways.items() if a >= 4 and b >= max(3, least) and c >= 3)


if __name__ == '__main__':
    print('form | seconds a token written | longest thought in 45 minutes | that 3 silent misses pay for | 4 | 5')
    for name, form in FORMS.items():
        for write in WRITES:
            print(f'{name} | {write} | ' + ' | '.join(map(str, longest(write, *form))))
    print('\nat .25, a thought of 64 | tokens of an answer | silent misses | minutes of the launch with the thought | for each silent miss | all three launches | for each silent miss')
    for answer, misses in ((32, 3), (127, 5)):
        one, all_three = launch(.25, 400, 64, answer), launch(.25, 400, 64, answer) + 2*launch(.25, 400, 0, answer)
        print(f'a thought of 64 | {answer} | {misses} | ' + ' | '.join(f'{x/60:.2f}' for x in (one, one/misses, all_three, all_three/misses)))
    print('\ntimes the slower speed | minutes for one silent miss, with whole functions, a thought of 1,400 tokens and 1 silent miss in 3, without loading')
    for times in (1, 2, 4):
        print(f'{times} | {3*(launch(.25, 400, 1400, 100) - LOAD)/COUNT/times/60:.1f}')
    print('\nscene | right at once | right with a thought | silent with a thought | passes if 3 silent misses are enough | 4 | 5 | 6')
    for name, scene in SCENES.items():
        print(name, '|', ' | '.join(f'{x:.0%}' for x in scene), '|', ' | '.join(f'{passes(scene, n):.1%}' for n in (3, 4, 5, 6)))
