"""Public recount from ranks and first discrepancies only."""

from collections import Counter
from recount import RAW, read
from trials_report import grades, solved


def main():
    assert __debug__
    book = read(RAW / "outlines.json")
    print("# Upper bounds on improvement after choosing the field name\n")
    print(
        "| Method | Correct | Absent name | Wrong action | Wrong name at first miss | Changeable | Upper bound |"
    )
    print("|---|---:|---:|---:|---:|---:|---:|")
    _, results = grades("usual01")
    for m in results:
        cases = book["fixed"][m]
        assert {k for k, e in cases.items() if e == "correct"} == solved(results[m])
        assert cases.keys() == {r["case"] for r in results[m]["items"]}
        hits = Counter(cases.values())
        numbers = [hits[k] for k in ("correct", "absent", "action", "role", "mutable")]
        assert sum(numbers) == 128 and numbers[1] == 3
        print("| " + m + " | " + " | ".join(map(str, numbers + [numbers[0] + numbers[-1]])) + " |")
    print("\n## Word ranges before naming their roles\n")
    print(
        "Over 256 fitting requests, counting how often the complete ordered set of ranges occurs in the top choices.\n"
    )
    print("| Depth | First | First two | First four | First eight | First sixteen |")
    print("|---|---:|---:|---:|---:|---:|")
    other = []
    blocks = {}
    assert len(book["folds"]) == 12
    for d in ("early", "late", "both"):
        group = [r for r in book["folds"] if r["depth"] == d]
        assert [q["fold"] for q in group] == list(range(4))
        assert all(len(q["typed"]) == len(q["other"]) == 64 for q in group)
        items = [x for q in group for x in q["typed"]]
        assert len({q["case"] for q in items}) == 256
        u = [x for q in group for x in q["other"]]
        assert all(i in (*range(1, 17), 99) for i in u)
        if d == "early":
            other = [(x["case"], k) for x, k in zip(items, u, strict=True)]
        assert other == [(x["case"], x["path"]) for x in items]
        print(
            "| " + d + " | " + " | ".join(str(sum(i <= k for i in u)) for k in (1, 2, 4, 8, 16)) + " |"
        )
        blocks[d] = items
    print("\n## Eight early proposals with the correct action supplied\n")
    print(
        "First uses the best range and its best label. Remaining columns allow an answer-aware choice of range and up to that many names per field.\n"
    )
    print("| Label depth | Rule | First | One | Two | Four | Eight |")
    print("|---|---|---:|---:|---:|---:|---:|")
    for d, items in blocks.items():
        for method in ("ridge", "neighbors", "mix"):
            points = [(r["path"], r["role"][method]) for r in items]
            assert all(1 <= a <= 40 or a == 99 for _, a in points)
            counts = [sum(p == 1 and a == 1 for p, a in points)] + [
                sum(p <= 8 and a <= k for p, a in points) for k in (1, 2, 4, 8)
            ]
            print("| " + d + " | " + method + " | " + " | ".join(map(str, counts)) + " |")


if __name__ == "__main__":
    main()
