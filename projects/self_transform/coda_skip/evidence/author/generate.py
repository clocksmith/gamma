"""Write deterministic clerical exercises in the current directory."""
import json
from pathlib import Path


records = []
labels = {}


def job(rule, cases):
    number = 1 + len(records) // 12
    assert len(cases) == 12
    assert len({sentence for sentence, result in cases}) == 12
    assert 4 <= sum(result for sentence, result in cases) <= 8, number
    for n, (sentence, result) in enumerate(cases, 1):
        key = f"p{number:02}-{n:02}"
        for field in (key, rule, sentence):
            assert field.isascii() and field.isprintable() and "|" not in field
        total = len(rule) + len(sentence)
        assert 90 <= total <= 155, (key, total)
        assert type(result) is bool
        records.append(dict(id=key, rule=rule, item=sentence))
        labels[key] = "Yes" if result else "No"


def clock(minutes):
    return f"{minutes // 60:02}:{minutes % 60:02}"


job(
    "A bin is eligible exactly when it holds 18 to 24 pens inclusive after both changes.",
    [
        (f"The bin held {a} pens. A clerk added {b} and then removed {c}.",
         18 <= a + b - c <= 24)
        for a, b, c in [
            (21, 7, 5), (19, 4, 6), (14, 9, 5), (20, 8, 3),
            (27, 6, 9), (12, 8, 4), (25, 4, 8), (18, 7, 7),
            (22, 9, 4), (29, 3, 12), (15, 12, 5), (23, 5, 10),
        ]
    ],
)

job(
    "A log is eligible if and only if copying comes after typing and before filing.",
    [
        ("Log from first to last: " + ", ".join(steps) + ".",
         steps.index("typing") < steps.index("copying") < steps.index("filing"))
        for steps in (
            row.split() for row in [
                "typing filing copying sorting", "sorting typing copying filing",
                "copying sorting typing filing", "typing sorting copying filing",
                "typing copying filing sorting", "filing typing sorting copying",
                "filing sorting copying typing", "typing copying sorting filing",
                "sorting copying filing typing", "sorting filing typing copying",
                "typing copying checking filing", "copying typing checking filing",
            ]
        )
    ],
)

job(
    "A session is eligible exactly when it lasts at least 45 minutes excluding breaks.",
    [
        (f"It ran from {clock(start)} to {clock(end)} with a {pause}-minute break.",
         end - start - pause >= 45)
        for start, end, pause in [
            (580, 635, 10), (750, 810, 15), (661, 710, 5), (855, 900, 5),
            (500, 575, 20), (723, 783, 16), (945, 1008, 12), (698, 742, 7),
            (1055, 1120, 20), (901, 952, 5), (828, 900, 30), (552, 612, 18),
        ]
    ],
)

job(
    "A card is eligible exactly when it has no black dots and at least one dot that is red or blue.",
    [
        (f"Dot counts on this card: red {r}, blue {b}, black {k}.",
         k == 0 and r + b >= 1)
        for r, b, k in [
            (0, 0, 0), (2, 3, 1), (4, 0, 0), (0, 1, 0),
            (0, 0, 2), (3, 0, 1), (0, 2, 3), (2, 1, 0),
            (1, 1, 0), (1, 0, 0), (3, 2, 0), (0, 4, 0),
        ]
    ],
)

job(
    "A receipt is eligible if and only if its listed total equals the sum of its three fees.",
    [
        (f"Fees: {a}, {b} and {c} credits. Listed total: {total} credits.",
         a + b + c == total)
        for a, b, c, total in [
            (12, 8, 7, 27), (18, 7, 11, 35), (6, 14, 6, 26), (23, 9, 8, 40),
            (9, 17, 3, 29), (25, 5, 10, 41), (15, 8, 11, 33), (6, 9, 16, 30),
            (14, 11, 8, 33), (21, 6, 12, 38), (8, 23, 7, 48), (17, 9, 4, 29),
        ]
    ],
)

job(
    "A request is eligible exactly when it arrives 2 to 5 calendar days before the show, inclusive.",
    [
        (f"The request arrived on May {arrival} for the May {show} show.",
         2 <= show - arrival <= 5)
        for arrival, show in [
            (13, 17), (7, 12), (24, 25), (11, 13), (16, 22), (3, 10),
            (20, 23), (12, 12), (25, 30), (8, 11), (5, 9), (19, 21),
        ]
    ],
)

job(
    "A roster is eligible if and only if its names are in alphabetical order from left to right.",
    [
        ("Roster: " + ", ".join(names) + ".", names == sorted(names))
        for names in (
            row.split() for row in [
                "Ada Asha Ari Bo", "Cam Cal Kay Lee", "Jan Jay Jen Jim",
                "Dee Eli Eve Flo", "Lex Leo Mia Ted", "Ira Kai Ken May",
                "Ali Eve Bea Tom", "Dot Fay Fox Fin", "Pam Pat Pia Pip",
                "Hal Kit Kim Uma", "Ben Bo Cal Bea", "Meg Mia Moe Val",
            ]
        )
    ],
)

job(
    "A kit is eligible if and only if exactly two of its three compartments contain supplies.",
    [
        (f"Supply counts in the three compartments: {a}, {b} and {c}.",
         sum(n > 0 for n in (a, b, c)) == 2)
        for a, b, c in [
            (3, 0, 8), (0, 0, 2), (4, 0, 0), (1, 2, 3),
            (0, 7, 1), (8, 6, 0), (0, 0, 0), (0, 1, 1),
            (2, 2, 2), (1, 0, 6), (0, 5, 0), (3, 4, 5),
        ]
    ],
)

job(
    "A bundle is eligible exactly when all its sheets can form stacks of six with none left over.",
    [
        (f"This bundle contains {count} sheets.", count % 6 == 0)
        for count in [42, 54, 65, 28, 63, 48, 24, 51, 84, 30, 72, 38]
    ],
)

job(
    "A group is eligible if and only if its largest and smallest orders differ by at most 4 units.",
    [
        (f"The four orders are for {a}, {b}, {c} and {d} units.",
         max(a, b, c, d) - min(a, b, c, d) <= 4)
        for a, b, c, d in [
            (10, 14, 9, 12), (23, 19, 21, 20), (4, 7, 9, 6), (16, 17, 18, 21),
            (8, 8, 8, 8), (7, 11, 9, 6), (19, 17, 23, 20), (13, 14, 16, 12),
            (6, 8, 5, 7), (8, 10, 14, 9), (11, 15, 16, 15), (25, 20, 18, 23),
        ]
    ],
)

job(
    "A list is eligible exactly when each ticket number is greater than the one just before it.",
    [
        ("Tickets in listed order: " + ", ".join(map(str, values)) + ".",
         all(x < y for x, y in zip(values, values[1:])))
        for values in [
            (7, 9, 14, 14), (21, 20, 22, 24), (8, 12, 15, 19), (17, 18, 20, 23),
            (25, 27, 26, 31), (6, 7, 8, 9), (10, 12, 12, 17), (35, 37, 42, 41),
            (3, 5, 9, 12), (9, 10, 19, 20), (26, 26, 29, 30), (13, 17, 21, 28),
        ]
    ],
)

job(
    "A batch is eligible exactly when it meets the minimum: 5 cards if urgent, 8 otherwise.",
    [
        (f"This batch has {count} cards. Its priority is {priority}.",
         count >= (5 if priority == "urgent" else 8))
        for count, priority in [
            (5, "urgent"), (7, "urgent"), (6, "standard"), (8, "standard"),
            (7, "standard"), (5, "standard"), (4, "urgent"), (6, "urgent"),
            (10, "standard"), (11, "urgent"), (8, "urgent"), (4, "standard"),
        ]
    ],
)

job(
    "A color poll is eligible exactly when more than half of all votes favor teal.",
    [
        (f"All votes: {teal} for teal, {gold} for gold and {plum} for plum.",
         teal > gold + plum)
        for teal, gold, plum in [
            (6, 3, 3), (10, 6, 5), (8, 5, 2), (14, 7, 6),
            (11, 4, 8), (9, 7, 2), (17, 6, 7), (5, 6, 3),
            (12, 5, 8), (15, 11, 4), (13, 3, 9), (7, 5, 3),
        ]
    ],
)

job(
    "A file is eligible if and only if its label contains exactly two digits and neither is zero.",
    [
        (f"The label on this file reads {code}.",
         sum(c.isdigit() for c in code) == 2 and "0" not in code)
        for code in [
            "LAN38V", "PY5DD2", "7H0MER", "FAX9QU", "6E5JA8", "8WXYD4",
            "NA77UL", "FAB008", "43WREN", "CY5KR1", "QT69X3", "4JAD0R",
        ]
    ],
)

job(
    "A shift is eligible exactly when it overlaps the 13:00 to 14:00 desk hour by at least 20 minutes.",
    [
        (f"Shift on that day: {clock(start)} to {clock(end)}.",
         min(end, 840) - max(start, 780) >= 20)
        for start, end in [
            (820, 870), (750, 799), (821, 871), (730, 800),
            (790, 810), (720, 900), (815, 833), (818, 848),
            (840, 910), (775, 801), (792, 811), (745, 790),
        ]
    ],
)

job(
    "A shelf is eligible if and only if the red book is immediately to the left of the blue book.",
    [
        ("Books from left to right: " + ", ".join(books) + ".",
         books.index("red") + 1 == books.index("blue"))
        for books in (
            row.split() for row in [
                "red tan blue green", "green blue red tan", "tan red blue green",
                "red blue tan green", "blue green tan red", "tan green red blue",
                "green red blue tan", "red blue green tan", "green red tan blue",
                "tan red green blue", "green tan red blue", "blue red green tan",
            ]
        )
    ],
)

job(
    "An order is eligible exactly when the boards provide at least one slot per badge.",
    [
        (f"Order: {badges} badges. Supplied: {boards} boards with {slots} slots each.",
         slots * boards >= badges)
        for badges, boards, slots in [
            (24, 3, 8), (31, 5, 6), (35, 6, 6), (26, 3, 9),
            (33, 4, 8), (54, 9, 6), (45, 6, 7), (36, 5, 7),
            (41, 7, 6), (21, 3, 7), (39, 4, 10), (48, 5, 9),
        ]
    ],
)

job(
    "A booklet is eligible if and only if its page count is odd and strictly below 25.",
    [
        (f"The total page count of this booklet is {n}.", n < 25 and n % 2 == 1)
        for n in [17, 24, 25, 29, 13, 20, 21, 19, 22, 23, 31, 14]
    ],
)

job(
    "A print run is eligible exactly when no two consecutive sheets use the same ink color.",
    [
        ("Ink colors in order: " + ", ".join(colors) + ".",
         all(a != b for a, b in zip(colors, colors[1:])))
        for colors in (
            row.split() for row in [
                "tan red red blue tan", "red blue red tan blue", "tan tan red blue red",
                "blue red tan red blue", "tan blue red blue red", "red tan blue red tan",
                "blue red tan tan blue", "red tan red blue blue", "tan red tan red tan",
                "red red tan blue tan", "red blue tan red blue", "blue tan blue red tan",
            ]
        )
    ],
)

job(
    "A box is eligible exactly when it has at least one handle or at least one strap, but not both types.",
    [
        (f"Fitting counts on box: handles {handles}, straps {straps}.",
         (handles > 0) != (straps > 0))
        for handles, straps in [
            (0, 2), (3, 1), (0, 0), (1, 1), (2, 0), (0, 1),
            (2, 2), (1, 0), (1, 2), (3, 0), (2, 1), (0, 3),
        ]
    ],
)

assert len(records) == len(labels) == 240
assert len({r["rule"] for r in records}) == 20
assert len({r["item"] for r in records}) == 240
assert list(labels) == sorted(labels)
Path("inputs.jsonl").write_text(
    "".join(json.dumps(r) + "\n" for r in records), encoding="ascii"
)
Path("labels.json").write_text(
    json.dumps(labels, indent=2, sort_keys=True) + "\n", encoding="ascii"
)
