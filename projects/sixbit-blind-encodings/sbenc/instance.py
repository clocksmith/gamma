"""Problem analysis for the shared-dictionary capacity problem.

Problem (paper section 1): a dictionary D of distinct strings is valid for files F when every file is the
concatenation of entries of D. Every entry must be *eligible*:
  * it is not equal to any whole file;
  * a single character (code point) is otherwise always eligible;
  * a longer string must occur as a substring of at least two distinct files and, in the capped variant,
    have UTF-8 length at most L bytes.
Positions are code points. Minimise |D| (or decide |D| <= K).

This module computes, independently of any solver:
  * for every (file, start) the ids of eligible strings starting there (string ids are canonical: equal
    strings get equal ids);
  * forced cuts: boundaries that no eligible interval crosses;
  * blocks: maximal stretches between forced cuts, deduplicated by content.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Block:
    text: str
    file: int            # representative occurrence
    start: int
    count: int           # number of occurrences across all files
    # intervals[i] = list of (j, xid) for eligible [i, j) inside the block (local positions)
    intervals: list = field(default_factory=list)


@dataclass
class Analysis:
    files: list
    L: int | None
    strings: dict        # xid -> string, for every eligible string that occurs inside some block
    blocks: list         # unique blocks
    forced_cuts: list    # per file, sorted list of forced boundaries (1..n-1)
    n_occ_blocks: int    # blocks counted with multiplicity

    @property
    def alphabet(self):
        return sorted(set("".join(self.files)))


def _utf8_prefix(s: str):
    out = [0]
    for ch in s:
        out.append(out[-1] + len(ch.encode("utf-8")))
    return out


def analyze(files: list[str], L: int | None) -> Analysis:
    if not files:
        raise ValueError("no files")
    nf = len(files)
    whole = set(files)
    whole_lens = {len(w) for w in files}
    prefix = [_utf8_prefix(s) for s in files]

    # ---- canonical ids of substrings that are eligible by the two-file and cap rules -------------
    # ids[f][i][l-1] = id of files[f][i:i+l]; level 1 = single characters (always kept);
    # level >= 2 kept only while the string occurs in >= 2 files and fits the cap. Both rules are
    # closed under taking prefixes, so a contiguous run of lengths 1..m(f,i) results.
    table: dict = {}
    ids = [[None] * len(s) for s in files]
    active = []
    for f, s in enumerate(files):
        for i, ch in enumerate(s):
            ids[f][i] = [table.setdefault((-1, ch), len(table))]
            active.append((f, i))
    length = 1
    while active:
        length += 1
        cand = []
        seen_files: dict = {}
        for f, i in active:
            s = files[f]
            if i + length > len(s):
                continue
            if L is not None and prefix[f][i + length] - prefix[f][i] > L:
                continue
            key = (ids[f][i][-1], s[i + length - 1])
            nid = table.setdefault(key, len(table))
            cand.append((f, i, nid))
            seen_files.setdefault(nid, set()).add(f)
        active = []
        for f, i, nid in cand:
            if len(seen_files[nid]) >= 2:
                ids[f][i].append(nid)
                active.append((f, i))

    def eligible_ends(f, i):
        """Yield (j, xid) for eligible [i, j) in file f (whole-file exclusion applied)."""
        s = files[f]
        for l, xid in enumerate(ids[f][i], start=1):
            if l in whole_lens and s[i:i + l] in whole:
                continue
            yield i + l, xid

    # ---- forced cuts ------------------------------------------------------------------------------
    forced = []
    for f, s in enumerate(files):
        n = len(s)
        reach = 0           # max eligible end over starts < k
        cuts = []
        for k in range(1, n):
            ends = [j for j, _ in eligible_ends(f, k - 1)]
            if ends:
                reach = max(reach, max(ends))
            if reach <= k:
                cuts.append(k)
        forced.append(cuts)

    # ---- blocks (deduplicated by content) ---------------------------------------------------------
    by_text: dict = {}
    n_occ = 0
    for f, s in enumerate(files):
        bounds = [0] + forced[f] + [len(s)]
        for a, b in zip(bounds, bounds[1:]):
            n_occ += 1
            t = s[a:b]
            if t in by_text:
                by_text[t].count += 1
            else:
                by_text[t] = Block(text=t, file=f, start=a, count=1)
    strings: dict = {}
    blocks = list(by_text.values())
    for blk in blocks:
        n = len(blk.text)
        blk.intervals = []
        for i in range(n):
            row = []
            for j, xid in eligible_ends(blk.file, blk.start + i):
                j -= blk.start
                if j > n:
                    break
                row.append((j, xid))
                if xid not in strings:
                    strings[xid] = blk.text[i:j]
            blk.intervals.append(row)
    return Analysis(files=files, L=L, strings=strings, blocks=blocks, forced_cuts=forced,
                    n_occ_blocks=n_occ)


def feasible(an: Analysis) -> bool:
    """True iff every block parses when all eligible intervals are allowed (the full candidate set)."""
    for blk in an.blocks:
        n = len(blk.text)
        ok = [False] * (n + 1)
        ok[0] = True
        for i in range(n):
            if ok[i]:
                for j, _ in blk.intervals[i]:
                    ok[j] = True
        if not ok[n]:
            return False
    return True


def stats(an: Analysis) -> dict:
    n_int = sum(len(r) for b in an.blocks for r in b.intervals)
    return {
        "files": len(an.files),
        "codepoints": sum(len(s) for s in an.files),
        "alphabet": len(an.alphabet),
        "forced_cuts": sum(len(c) for c in an.forced_cuts),
        "blocks_with_multiplicity": an.n_occ_blocks,
        "unique_blocks": len(an.blocks),
        "unique_block_codepoints": sum(len(b.text) for b in an.blocks),
        "candidate_entries": len(an.strings),
        "candidate_intervals": n_int,
        "feasible": feasible(an),
    }
