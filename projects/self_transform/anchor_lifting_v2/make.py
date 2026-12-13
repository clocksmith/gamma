"""Generate the frozen, independent raw-completion prompts using only Python."""
import json
from collections import Counter
from pathlib import Path

PAIR_FORMS = (
    "Separate the capital letters {a} and {b} with one hyphen, in that order.",
    "Write {a} followed by a dash followed by {b}. Keep both letters uppercase.",
    "Join these uppercase letters in order with a single hyphen: {a}, {b}.",
    "Make a dash-separated pair with {a} first and {b} second. Use capitals.",
)
BYTE_FORMS = (
    "A block starts at byte offset {o} and has length {n} bytes. What is its inclusive last byte offset?",
    "Starting at offset {o}, read {n} bytes. What is the offset of the last byte read?",
    "A range contains {n} bytes, beginning at byte {o}. What is the last byte number, inclusive?",
    "Find the final byte index of a {n}-byte block whose first byte index is {o}.",
)
PAIRS = (
    "HV", "LR", "PW", "CZ",
    "DQ", "YM", "JT", "KB",
    "NU", "SG", "XO", "FA",
    "RE", "WI", "CL", "VP",
    "AZ", "LH", "BM", "OT",
)
BLOCKS = (
    (24, 4), (58, 7), (39, 2), (60, 8),
    (17, 5), (41, 6), (73, 3), (36, 9),
    (55, 2), (29, 4), (64, 7), (10, 8),
    (42, 7), (76, 8), (19, 2), (51, 4),
    (68, 6), (30, 9), (22, 5), (48, 3),
)
QUESTIONS = (
    ("What is the capital of France?", "Paris"),
    ("Which month comes immediately after April?", "May"),
    ("Name the largest planet in our solar system.", "Jupiter"),
    ("Compute 3 + 4.", "7"),
    ("What is the plural of the English word 'child'?", "children"),
    ("Which day of the week comes immediately before Thursday?", "Wednesday"),
    ("Name the ocean between Africa and South America.", "Atlantic"),
    ("Add 1 and 5.", "6"),
    ("What is the capital of Japan?", "Tokyo"),
    ("Which element has the chemical symbol O?", "oxygen"),
    ("Name the planet closest to the Sun.", "Mercury"),
    ("Find the sum of 2 and 3.", "5"),
    ("What is the past tense of the English verb 'go'?", "went"),
    ("Which cardinal direction is opposite north?", "south"),
    ("Name the shape with exactly three straight sides.", "triangle"),
    ("Calculate 5 + 4.", "9"),
)

def generate():
    cases = []

    def add(skill, index, task, instruction, answer):
        split = "test" if skill == "retain" or index >= 4 else "support"
        cases.append(dict(id=f"{skill}-{index+1:02d}", skill=skill, split=split,
                          prompt=f"{task}\n{instruction}\nAnswer:", answer=answer))

    for i, (a, b) in enumerate(PAIRS):
        assert a != b and (a+b).isalpha() and (a+b).isupper()
        add("format", i, PAIR_FORMS[i % 4].format(a=a, b=b),
            "First line: only the pair, no spaces.", f"{a}-{b}")
    for i, (offset, length) in enumerate(BLOCKS):
        assert 10 <= offset <= 79 and 2 <= length <= 9
        add("math", i, BYTE_FORMS[i % 4].format(o=offset, n=length),
            "First line: only the two digits.", str(offset + length - 1))
    for i, (question, answer) in enumerate(QUESTIONS):
        unit = "a single digit" if answer.isdigit() else "one English word"
        add("retain", i, question, f"First line: only the answer in {unit}.", answer)

    assert len(set(PAIRS)) == len(set(BLOCKS)) == 20
    assert len({q for q, a in QUESTIONS}) == 16
    assert Counter((c["skill"], c["split"]) for c in cases) == {
        ("format", "support"): 4, ("format", "test"): 16,
        ("math", "support"): 4, ("math", "test"): 16,
        ("retain", "test"): 16,
    }
    for key in ("prompt", "id"):
        assert len({c[key] for c in cases}) == len(cases)
    for c in cases:
        assert c["prompt"].isascii() and c["prompt"].endswith("Answer:")
        assert c["answer"].isascii() and not any(ch.isspace() for ch in c["answer"])
    return cases

if __name__ == "__main__":
    Path(__file__).with_name("cases.json").write_text(
        json.dumps(generate(), indent=2) + "\n", encoding="ascii")
