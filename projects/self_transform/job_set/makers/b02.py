import re


def solve(text):
    count = 0
    for temp, volume in re.findall(r"(-?\d+)C (\d+)ml", text):
        if 2 <= int(temp) <= 8 and int(volume) >= 5:
            count += 1
    return str(count)


def _temp_ok(rng):
    if rng.random() < 0.45:
        return rng.choice((2, 8))
    return rng.randint(3, 7)


def _temp_bad(rng):
    if rng.random() < 0.65:
        return rng.choice((1, 9))
    return rng.choice((0, 0, 10, 10, 11, 12, 13))


def _vol_ok(rng):
    r = rng.random()
    if r < 0.4:
        return 5
    if r < 0.85:
        return rng.randint(6, 10)
    return rng.choice((11, 12, 15, 20))


def _vol_bad(rng):
    if rng.random() < 0.6:
        return 4
    return rng.randint(1, 3)


def make(rng):
    target = rng.randrange(5)
    samples = [(_temp_ok(rng), _vol_ok(rng)) for _ in range(target)]
    while len(samples) < 5:
        r = rng.random()
        if r < 0.45:
            samples.append((_temp_bad(rng), _vol_ok(rng)))
        elif r < 0.90:
            samples.append((_temp_ok(rng), _vol_bad(rng)))
        else:
            samples.append((_temp_bad(rng), _vol_bad(rng)))
    rng.shuffle(samples)
    return "; ".join("%dC %dml" % s for s in samples)
