#!/usr/bin/env python3
"""Export a byte-faithful W2 path-flow problem for an independent solver."""
from collections import defaultdict
from pathlib import Path

CAP = 160


def inventory(programs):
    if not programs or any(not p for p in programs) or len(set(programs)) != len(programs):
        raise ValueError("W2 requires distinct nonempty programs")
    whole = set(programs)
    owners = defaultdict(set)
    for i, program in enumerate(programs):
        for start in range(len(program)):
            width = 0
            for end in range(start + 1, len(program) + 1):
                width += len(program[end - 1].encode("utf-8"))
                if width > CAP:
                    break
                word = program[start:end]
                if word not in whole:
                    owners[word].add(i)
    return sorted(word for word, files in owners.items() if len(word) == 1 or len(files) >= 2)


def export_mps(programs, destination, budget=None):
    words = inventory(programs)
    labels = {word: i for i, word in enumerate(words)}
    lengths = sorted({len(word) for word in words})
    arcs_by_word = [[] for _ in words]
    arcs = []
    for file, program in enumerate(programs):
        for start in range(len(program)):
            for width in lengths:
                end = start + width
                if end > len(program):
                    break
                label = labels.get(program[start:end])
                if label is None:
                    continue
                arcs_by_word[label].append(len(arcs))
                arcs.append((file, start, end))
    with Path(destination).open("w", encoding="ascii") as mps:
        mps.write("NAME W2FLOW\nROWS\n N COST\n")
        if budget is not None:
            mps.write(" L BUDGET\n")
        for index in range(len(arcs)):
            mps.write(f" L U{index}\n")
        for file, program in enumerate(programs):
            for position in range(len(program) + 1):
                mps.write(f" E P{file}_{position}\n")
        mps.write("COLUMNS\n")
        for label, edges in enumerate(arcs_by_word):
            mps.write(f"    y{label} COST 1\n")
            if budget is not None:
                mps.write(f"    y{label} BUDGET 1\n")
            for index in edges:
                mps.write(f"    y{label} U{index} -1\n")
        for index, (file, start, end) in enumerate(arcs):
            mps.write(f"    e{index} U{index} 1 P{file}_{start} 1\n")
            mps.write(f"    e{index} P{file}_{end} -1\n")
        mps.write("RHS\n")
        if budget is not None:
            mps.write(f"    R BUDGET {budget}\n")
        for file, program in enumerate(programs):
            mps.write(f"    R P{file}_0 1 P{file}_{len(program)} -1\n")
        if words:
            mps.write("BOUNDS\n")
            for label in range(len(words)):
                mps.write(f" BV B y{label}\n")
        mps.write("ENDATA\n")
    return words, len(arcs)


def check_witness(programs, words, budget):
    """Solver-free replay by defining entry eligibility from scratch."""
    if len(words) > budget or len(set(words)) != len(words):
        return False
    for word in words:
        if not word or word in programs or len(word.encode("utf-8")) > CAP:
            return False
        if sum(word in program for program in programs) < (1 if len(word) == 1 else 2):
            return False
    encoded_words = [word.encode("utf-8") for word in words]
    for program in programs:
        source = program.encode("utf-8")
        reached = {0}
        for start in range(len(source)):
            if start in reached:
                reached.update(start + len(word) for word in encoded_words if source.startswith(word, start))
        if len(source) not in reached:
            return False
    return True
