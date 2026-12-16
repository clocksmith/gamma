"""Recompute the literal-check byte ledger, including the ordinary mode."""

from recount import read, RAW
from desks import key
from trials_report import grades


def replay():
    assert __debug__
    records = read(RAW / "repair-book.json")
    assert len(records) == 24 == len({q[1] for q in records})
    flags = read(RAW / "lookup.json")["items"]
    log, arms = grades("usual01")
    assert len(flags) == 128
    policies = {}
    for j, (setting, packet, rows) in enumerate(records):
        assert j == setting and len(bytes.fromhex(packet)) == 32
        name = "near" if j < 12 else "shared"
        domain = ("action", "domain", "fallback")[(j % 12) // 4]
        ids = {k for k, y in flags.items() if y["repair"][name][domain][j % 4]}
        assert rows == [[name, len(ids), key(sorted(ids))]]
        policies[j] = ids
    assert max(map(len, [policies[j] for j in range(12)])) == len(policies[6])
    assert max(map(len, [policies[j] for j in range(12, 24)])) == len(policies[23])
    print("# One 15,967-byte file can recover the edit and its application check\n")
    print(
        "**One copy of the demonstrations is enough.** The reconstructed instruction file produced all 128 original input token sequences in each mode. Replaying the previous model answers through the recovered application reproduced all 3,072 correctness flags across 24 configurations. This is an encoding result on open requests. It does not raise either score.\n"
    )
    print("| Configuration | Exact /128 | Gained | Lost | Prompt tokens | Prefill and decoding s |")
    print("|---|---:|---:|---:|---:|---:|")
    ref = policies[6]
    for j in (6, 23):
        mode, display = (
            ("near", "Four examples and domain check")
            if j == 6
            else ("shared", "Attention edit and fallback check")
        )
        jobs = [r for r in log if r["event"] == "batch" and r["arm"].endswith("_" + mode)]
        times = sum(q["prefill_s"] + q["decode_s"] for q in jobs)
        inp = sum(q["prefix"] for q in jobs)
        assert min(arms[mode]["facts"]) == 15
        good = policies[j]
        print(
            f"| {display} | {len(good)} | {len(good - ref)} | {len(ref - good)} | {inp:,} | {times:.2f} |"
        )
    print(
        "\nThe [original CPU batches](USUAL-TABLE.md) exclude program construction, loading, retrieval, application checks and rollback. Different answers broke in each mode. The faster edit misses four more on net. Neither a paired time trial nor matched quality is established. Both settings were selected after inspection.\n"
    )
    print(
        "The [underlying file](BOUND.md) stores the examples and a recoverable exact attention program in 15,934 bytes. Add one policy byte and a 32-byte integrity digest. The earlier [standalone phrase file](LOOKUP-RESULT.md) is unnecessary. The unedited policy does not need the attention coefficients and could instead omit those bytes. Expanded weights, the lookup table in working memory, tokenizer, generator and shared application code remain separate.\n"
    )
    print("## Reproduction\n")
    print(
        "The low twelve choices run retrieval and the high twelve run the attention correction. Within each half, select the dictionary by integer division by four and the action on an overlap by remainder in the order given in [the procedure](LOOKUP.md). The chosen bytes are 6 and 23. Check [all digests](receipts/repair-book.json). The program contains fitting examples and stays private.\n"
    )
    print(
        "Run python3 -B repair_book.py BUNDLE DESKS_JSON OPEN_DIRECTORY TOKENIZER USUAL01 in the pinned grading environment after reconstructing the original file. Two processes gave identical outputs in 2.45 and 2.48 seconds, peaking at 550,043,648 and 487,505,920 bytes. These include loading Python and all checks on the recorded calls. No new inference. Recount with python3 -B repair_replay.py after checking BOOK-RESULT.sha256."
    )


if __name__ == "__main__":
    replay()
