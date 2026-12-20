import re

OPTIONS = ["4", "6", "7", "8", "11", "12"]

# (starts on Sunday, shift length in hours) pairs that lead to each answer.
COMBOS = {
    "4": [(False, 4), (False, 4), (False, 4), (True, 2)],
    "6": [(False, 6), (False, 6), (False, 7), (False, 7), (True, 3)],
    "7": [(False, 8)],
    "8": [(False, 9), (True, 4)],
    "11": [(False, 12)],
    "12": [(False, 13), (True, 6), (True, 7)],
}
OTHER_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
START_MINUTES = [0, 0, 0, 0, 0, 30, 30, 30, 30, 15, 15, 45, 45,
                 5, 10, 20, 25, 35, 40, 50, 55]


def solve(text):
    m = re.search(r"starts (\w{3}) (\d\d):(\d\d) and ends at (\d\d):(\d\d)", text)
    start = int(m.group(2)) * 60 + int(m.group(3))
    end = int(m.group(4)) * 60 + int(m.group(5))
    minutes = (end - start) % 1440
    if minutes > 6 * 60:
        minutes -= 60
    if m.group(1) == "Sun":
        minutes *= 2
    if minutes % 60 == 0:
        return str(minutes // 60)
    return str(minutes / 60.0)


def make(rng):
    answer = rng.choice(OPTIONS)
    sunday, hours = rng.choice(COMBOS[answer])
    day = "Sun" if sunday else rng.choice(OTHER_DAYS)
    cross = rng.random() < min(0.5, hours / 24.0 + 0.15)
    minute = rng.choice(START_MINUTES)
    starts = []
    for h in range(24):
        s = h * 60 + minute
        e = s + hours * 60
        if e == 1440:
            continue
        if (e > 1440) == cross:
            starts.append(s)
    s = rng.choice(starts)
    e = (s + hours * 60) % 1440
    return "Shift starts %s %02d:%02d and ends at %02d:%02d." % (
        day, s // 60, s % 60, e // 60, e % 60)
