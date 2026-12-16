"""Compare previously generated calls on the same open request identifiers."""

import sys
from phrase_summary import comparison
from pointer_report import audit
from trials_report import solved


def table(labels):
    left, right = comparison()
    print("# What changes against the strongest existing complete calls?\n")
    print("| Program | Against | Both | Gained | Lost | Neither | Union |")
    print("|---|---|---:|---:|---:|---:|---:|")
    rivals = [("Examples with phrase check", left), ("By domain", right)]
    notes = []
    for label in labels:
        name, r, log = audit(label)
        q = solved(r)
        ids = {row["case"] for row in r["items"]}
        assert len(ids) == 128 and len(r["items"]) == 128
        for old, ref in rivals:
            assert ref <= ids and q <= ids
            print(
                f"| {name} | {old} | {len(q & ref)} | {len(q - ref)} | {len(ref - q)} | {len(ids - (q | ref))} | {len(q | ref)} |"
            )
        wrong = sum(row["action"] and not row["fields"] for row in r["items"])
        assert wrong + len(q) == sum(x["action"] for x in r["items"])
        notes.append(
            f"{name} got the action right and the fields wrong on {wrong} calls. "
            f"The expanded coefficients occupied {next(x['bytes'] for x in log if x['event'] == 'attached'):,} bytes. "
            f"Verification after the six removals took {sum(x['verify_s'] for x in log if x['event'] == 'closed'):.2f} seconds."
        )
        rivals.append((name, q))
    print(
        "\nUnion gives an answer-aware choice between completed predictions. It excludes rewriting or mixing their fields."
    )
    for note in notes:
        print("\n" + note)


if __name__ == "__main__":
    table(sys.argv[1:])
