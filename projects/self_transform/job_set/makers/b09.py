import re

_TEXT = r"Pressed on (Mon|Tue|Wed|Thu|Fri|Sat|Sun); test due (\d+) days? later; (hard|soft) wheel"

_WEEK = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def solve(text):
    """Test day: calendar days after pressing; a weekend moves on to Mon, or back to Fri if soft."""
    m = re.search(_TEXT, text)
    pressed, days, wheel = m.group(1), int(m.group(2)), m.group(3)
    day = _WEEK[(_WEEK.index(pressed) + days) % 7]
    if day in ("Sat", "Sun"):
        return "Fri" if wheel == "soft" else "Mon"
    return day


def make(rng):
    """One new item: pressing day, days until the test, and hard or soft wheel."""
    target = rng.choices(("Mon", "Tue", "Wed", "Thu", "Fri"), weights=(5, 4, 4, 4, 5))[0]
    wheel = rng.choice(("hard", "soft"))
    landing = target
    if target in ("Mon", "Fri") and rng.random() < 0.68:
        landing = rng.choice(("Sat", "Sun"))
        wheel = "hard" if target == "Mon" else "soft"
    pressed = rng.choice(_WEEK[:5])
    gap = (_WEEK.index(landing) - _WEEK.index(pressed)) % 7
    spans = [d for d in (gap, gap + 7) if 2 <= d <= 11]
    days = rng.choice(spans)
    return "Pressed on %s; test due %d days later; %s wheel" % (pressed, days, wheel)
