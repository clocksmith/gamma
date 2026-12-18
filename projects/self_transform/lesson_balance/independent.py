"""Grade all lesson subsets against two pinned open records, using exact arithmetic.

Run with python3 -I -B independent.py PATH_TO_ZLIB.
"""
from fractions import Fraction
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import struct
import sys
import zlib


ROOT = Path(__file__).resolve().parent.parent
PREDICTIONS = "898b7bc3b2ea6311802b564ce32113c8322a5d59906df1f421d683270b13a608"
GRADES = "2d301d7d5859b2651c23e6871535008b6bfa5ea94b7f47cbea6933437c6cf2ea"
JOBS = [f"j{i:02}" for i in range(1, 21)]
LESSONS = 16
TESTS = 8
FULL = (1 << LESSONS) - 1
BLOCK = struct.Struct(f"<{FULL + 1}H")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pinned(path, expected):
    raw = (ROOT / path).read_bytes()
    require(sha256(raw).hexdigest() == expected, f"Wrong input digest for {path}")
    return raw


def decompress(data):
    size = len(JOBS) * BLOCK.size
    stream = zlib.decompressobj()
    raw = stream.decompress(data, size + 1)
    require(stream.eof and not stream.unused_data and len(raw) == size,
            "Expected one complete zlib stream of 20 blocks of 65536 uint16 votes")
    return raw


def pack(pairs):
    """One byte per question, least significant bit first in request order."""
    require(len(pairs) == TESTS and all(p in ("00", "01", "10", "11") for p in pairs),
            "Invalid two-question answer vector")
    return sum(int(pair[q]) << (q * TESTS + t)
               for t, pair in enumerate(pairs) for q in range(2))


def check_controls(raw, old):
    records = old["records"]
    require(sorted(records) == JOBS, "Incorrect job coverage")
    for field, expected in (("teaching", range(320)), ("later", range(320, 480))):
        indices = [i for row in records.values() for i in row[field]]
        require(sorted(indices) == list(expected), f"Incorrect {field} coverage")
    digest = sha256()
    masks = {}
    for index, job in enumerate(JOBS):
        row = records[job]
        for field, n in (("teaching", LESSONS), ("later", TESTS)):
            ids = row[field]
            require(len(ids) == n and ids == sorted(ids), f"{job} incorrect {field} order")
        flags = row["corrections"]
        require(len(flags) == LESSONS and all(type(x) is bool for x in flags),
                f"{job} invalid correction flags")
        corrections = sum(1 << i for i, flag in enumerate(flags) if flag)
        masks[job] = corrections
        controls = [0, FULL, corrections, FULL ^ corrections]
        controls.extend(FULL ^ (1 << i) for i in range(LESSONS))
        for mask, pairs in zip(controls, row["outputs"], strict=True):
            offset = BLOCK.size * index + 2 * mask
            actual = int.from_bytes(raw[offset:offset + 2], "little")
            require(actual == pack(pairs), f"{job} disagrees with old votes at mask {mask}")
            digest.update("".join(pairs).encode("ascii"))
    require(digest.hexdigest() == old["digest"], "Old prediction digest mismatch")
    return masks


def shapley(values, members):
    """Average each member's marginal over predecessor sets in random permutations."""
    increments = [0] * LESSONS
    for i in range(LESSONS):
        bit = 1 << i
        if members & bit:
            # In each block, the first half omits i and the second half includes it.
            for start in range(0, FULL + 1, 2 * bit):
                for mask in range(start, start + bit):
                    increments[mask.bit_count()] += values[mask + bit] - values[mask]
    return sum(Fraction(total, LESSONS * comb(LESSONS - 1, k))
               for k, total in enumerate(increments))


def evaluate(votes, target, corrections):
    # A request fails once if either bit differs, including when both differ.
    errors = (word ^ target for word in votes)
    values = [TESTS - ((x | (x >> TESTS)) & 255).bit_count() for x in errors]
    size = corrections.bit_count()
    require(size <= LESSONS - size, "Too few confirmations for size matching")
    uniform = [s for s in range(FULL + 1) if s.bit_count() == size]
    matched = [s for s in uniform if not (s & corrections)]
    require(len(uniform) == comb(LESSONS, size) and len(matched) == comb(LESSONS - size, size),
            "Incomplete equal-size subsets")
    scores = {
        "none": Fraction(values[0]),
        "corrections_only": Fraction(values[corrections]),
        "matched_confirmations": Fraction(sum(values[s] for s in matched), len(matched)),
        "matched_uniform": Fraction(sum(values[s] for s in uniform), len(uniform)),
        "confirmations_only": Fraction(values[FULL ^ corrections]),
        "all": Fraction(values[FULL]),
    }
    split = {"corrections": shapley(values, corrections),
             "confirmations": shapley(values, FULL ^ corrections)}
    require(sum(split.values()) == scores["all"] - scores["none"], "Shapley identity failed")
    return {"lessons_corrected": size, "matched_subsets": len(matched),
            "uniform_subsets": len(uniform), "correct": scores, "shapley": split}


def summarize(raw, old, masks, grades):
    require(len(grades) == len(JOBS) * TESTS and len({g["id"] for g in grades}) == len(grades),
            "Incorrect grade coverage")
    jobs = {}
    compare = {"wins": 0, "ties": 0, "losses": 0}
    for index, job in enumerate(JOBS):
        later = [grades[t - 320] for t in old["records"][job]["later"]]
        require(all(g["id"].startswith(job + "-") for g in later), f"{job} misaligned grades")
        target = pack([g["truth"] for g in later])
        votes = BLOCK.unpack_from(raw, index * BLOCK.size)
        jobs[job] = evaluate(votes, target, masks[job])
        scores = jobs[job]["correct"]
        gap = scores["corrections_only"] - scores["matched_confirmations"]
        compare["wins" if gap > 0 else "losses" if gap < 0 else "ties"] += 1
    totals = {field: {key: sum(row[field][key] for row in jobs.values())
                      for key in jobs[JOBS[0]][field]} for field in ("correct", "shapley")}
    return {"uncompressed_sha256": sha256(raw).hexdigest(),
            "corrections_vs_matched_confirmations": compare, "totals": totals, "jobs": jobs}


def main(path):
    old = json.loads(pinned("lesson_removal/predictions.json", PREDICTIONS))
    raw = decompress(path.read_bytes())
    masks = check_controls(raw, old)
    labels = pinned("local_selection/grades.jsonl", GRADES)
    result = summarize(raw, old, masks, list(map(json.loads, labels.splitlines())))
    print(json.dumps(result, default=str, sort_keys=True))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]))
