"""Deterministic passage splitter producing stable span IDs (P1..Pn).

Supports prose, contracts, manuals, papers, and code files using Python's
standard library only.
"""

from __future__ import annotations

import ast
import hashlib
import re
from dataclasses import dataclass
from typing import List, Sequence

VALID_KINDS = ("code", "contracts", "manuals", "papers", "prose")

_CLAUSE_START_RE = re.compile(
    r"^(?:Section|Clause|Article|Exhibit|Schedule|Addendum|Appendix)\s+\S+"
    r"|^\d+(?:\.\d+)*\.?\s+[A-Z]",
)


@dataclass(frozen=True)
class Passage:
    """A single numbered passage within a document."""

    span_id: str
    index: int
    text: str
    start_char: int
    end_char: int
    kind: str

    def to_dict(self) -> dict:
        return {
            "span_id": self.span_id,
            "index": self.index,
            "text": self.text,
            "start_char": self.start_char,
            "end_char": self.end_char,
            "kind": self.kind,
        }

    def format_tagged(self) -> str:
        return f"[{self.span_id}]\n{self.text}"


def compute_text_sha256(text: str) -> str:
    """Return the lowercase SHA-256 hex digest of UTF-8 encoded text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _line_offsets(text: str) -> List[int]:
    """Return the character start offset of each 1-indexed line (index 0 unused)."""
    offsets = [0, 0]
    pos = 0
    for line in text.splitlines(keepends=True):
        pos += len(line)
        offsets.append(pos)
    return offsets


def _split_python_code(text: str) -> List[tuple[int, int]]:
    """Split valid Python source into top-level definition/block char spans."""
    tree = ast.parse(text)
    if not tree.body:
        stripped = text.strip()
        if not stripped:
            return []
        start = text.index(stripped)
        return [(start, start + len(stripped))]

    lines = text.splitlines(keepends=True)
    offsets = _line_offsets(text)
    total_lines = len(lines)

    # Build raw node line ranges (1-based, inclusive).
    raw_ranges: List[tuple[int, int, bool]] = []
    for node in tree.body:
        start_line = node.lineno
        if getattr(node, "decorator_list", None):
            start_line = min(start_line, min(d.lineno for d in node.decorator_list))
        end_line = getattr(node, "end_lineno", start_line) or start_line
        is_def = isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        raw_ranges.append((start_line, end_line, is_def))

    # Attach immediately preceding contiguous comment lines to each node.
    adjusted: List[tuple[int, int, bool]] = []
    prev_end = 0
    for start_line, end_line, is_def in raw_ranges:
        s = start_line
        while s - 1 > prev_end and lines[s - 2].lstrip().startswith("#"):
            s -= 1
        adjusted.append((s, end_line, is_def))
        prev_end = end_line

    # Merge consecutive non-def top-level statements that are NOT separated by
    # a blank line (e.g., grouped imports or grouped constants).
    merged: List[tuple[int, int]] = []
    for s, e, is_def in adjusted:
        if not merged:
            merged.append((s, e))
            last_is_def = is_def
            continue
        prev_s, prev_e = merged[-1]
        has_blank_between = any(
            lines[ln - 1].strip() == "" for ln in range(prev_e + 1, s)
        )
        if not is_def and not last_is_def and not has_blank_between:
            merged[-1] = (prev_s, e)
        else:
            merged.append((s, e))
            last_is_def = is_def

    # Capture any trailing standalone comments if present.
    if merged and merged[-1][1] < total_lines:
        tail_lines = [
            ln for ln in range(merged[-1][1] + 1, total_lines + 1)
            if lines[ln - 1].strip()
        ]
        if tail_lines:
            merged.append((tail_lines[0], tail_lines[-1]))

    spans: List[tuple[int, int]] = []
    for s, e in merged:
        char_start = offsets[s]
        char_end = offsets[e + 1] if e + 1 < len(offsets) else len(text)
        chunk = text[char_start:char_end]
        ltrim = len(chunk) - len(chunk.lstrip("\n"))
        rtrim = len(chunk) - len(chunk.rstrip())
        c_start = char_start + ltrim
        c_end = char_end - rtrim
        if c_start < c_end:
            spans.append((c_start, c_end))
    return spans


def _split_generic_code(text: str) -> List[tuple[int, int]]:
    """Fallback code splitter: split on blank lines before unindented lines."""
    lines = text.splitlines(keepends=True)
    if not lines:
        return []
    offsets = _line_offsets(text)
    spans: List[tuple[int, int]] = []
    block_start: int | None = None
    block_end: int | None = None
    saw_blank = False

    for idx, line in enumerate(lines, start=1):
        if line.strip() == "":
            saw_blank = True
            continue
        indent = len(line) - len(line.lstrip(" \t"))
        if block_start is None:
            block_start = idx
            block_end = idx
        elif saw_blank and indent == 0:
            c_start = offsets[block_start]
            c_end = offsets[block_end + 1] if block_end + 1 < len(offsets) else len(text)
            spans.append((c_start, c_end - (len(text[c_start:c_end]) - len(text[c_start:c_end].rstrip()))))
            block_start = idx
            block_end = idx
        else:
            block_end = idx
        saw_blank = False

    if block_start is not None and block_end is not None:
        c_start = offsets[block_start]
        c_end = offsets[block_end + 1] if block_end + 1 < len(offsets) else len(text)
        spans.append((c_start, c_end - (len(text[c_start:c_end]) - len(text[c_start:c_end].rstrip()))))
    return spans


def _split_paragraphs(text: str, split_clauses: bool = False) -> List[tuple[int, int]]:
    """Split text into blank-line-delimited paragraphs (and optionally clauses)."""
    spans: List[tuple[int, int]] = []
    # Find non-blank-line runs.
    pos = 0
    length = len(text)
    for match in re.finditer(r"(?:\r?\n)[ \t]*(?:\r?\n)+", text):
        chunk_start = pos
        chunk_end = match.start()
        _append_subchunks(text, chunk_start, chunk_end, spans, split_clauses)
        pos = match.end()
    if pos < length:
        _append_subchunks(text, pos, length, spans, split_clauses)
    return spans


def _append_subchunks(
    text: str,
    start: int,
    end: int,
    out: List[tuple[int, int]],
    split_clauses: bool,
) -> None:
    chunk = text[start:end]
    if not chunk.strip():
        return
    if not split_clauses:
        ltrim = len(chunk) - len(chunk.lstrip())
        rtrim = len(chunk) - len(chunk.rstrip())
        out.append((start + ltrim, end - rtrim))
        return

    # Within a block without blank lines, split on lines that start a new clause.
    lines = chunk.splitlines(keepends=True)
    cur_offset = start
    sub_start: int | None = None
    sub_end: int = start
    for line in lines:
        line_len = len(line)
        stripped = line.strip()
        if stripped and sub_start is not None and _CLAUSE_START_RE.match(stripped):
            sub_chunk = text[sub_start:sub_end]
            ltrim = len(sub_chunk) - len(sub_chunk.lstrip())
            rtrim = len(sub_chunk) - len(sub_chunk.rstrip())
            if sub_start + ltrim < sub_end - rtrim:
                out.append((sub_start + ltrim, sub_end - rtrim))
            sub_start = cur_offset
        elif stripped and sub_start is None:
            sub_start = cur_offset
        cur_offset += line_len
        if stripped:
            sub_end = cur_offset

    if sub_start is not None:
        sub_chunk = text[sub_start:sub_end]
        ltrim = len(sub_chunk) - len(sub_chunk.lstrip())
        rtrim = len(sub_chunk) - len(sub_chunk.rstrip())
        if sub_start + ltrim < sub_end - rtrim:
            out.append((sub_start + ltrim, sub_end - rtrim))


def split_passages(text: str, kind: str = "prose") -> List[Passage]:
    """Deterministically split a document into numbered passages P1..Pn.

    Args:
        text: Full document text.
        kind: One of "code", "contracts", "manuals", "papers", "prose".

    Returns:
        Ordered list of Passage objects with stable span IDs P1..Pn.
    """
    if kind not in VALID_KINDS:
        raise ValueError(f"Unsupported kind {kind!r}; expected one of {VALID_KINDS}")
    if not text or not text.strip():
        return []

    if kind == "code":
        try:
            char_spans = _split_python_code(text)
        except SyntaxError:
            char_spans = _split_generic_code(text)
    elif kind == "contracts":
        char_spans = _split_paragraphs(text, split_clauses=True)
    else:
        char_spans = _split_paragraphs(text, split_clauses=False)

    passages: List[Passage] = []
    for idx, (s, e) in enumerate(char_spans, start=1):
        passages.append(
            Passage(
                span_id=f"P{idx}",
                index=idx,
                text=text[s:e],
                start_char=s,
                end_char=e,
                kind=kind,
            )
        )
    return passages


def format_passages(passages: Sequence[Passage]) -> str:
    """Render passages with explicit [Pn] span tags."""
    return "\n\n".join(p.format_tagged() for p in passages)
