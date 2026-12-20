import re

_PAT = r"^\s*You leave at (\d{1,2}):(\d{2}) and it is (dry|raining)\s*\.?\s*$"

_OPTIONS = ("0", "3", "6", "9", "11", "14", "17")


def _wait(hour, minute, raining):
    """Minutes waited at the stop after walking there."""
    walk = 15 if raining else 12
    arrive = hour * 60 + minute + walk
    return (-arrive) % 20                 # buses leave every 20 minutes from :00


def solve(text):
    m = re.match(_PAT, text)
    return str(_wait(int(m.group(1)), int(m.group(2)), m.group(3) == "raining"))


def make(rng):
    target = int(rng.choice(_OPTIONS))
    raining = rng.random() < 0.5
    walk = 15 if raining else 12
    hour = rng.randint(5, 22)
    # leaving minute that makes the arrival fall `target` minutes before a bus
    minute = (-target - walk) % 20 + 20 * rng.randrange(3)
    weather = "raining" if raining else "dry"
    return "You leave at %02d:%02d and it is %s." % (hour, minute, weather)
