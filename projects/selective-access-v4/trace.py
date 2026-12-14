"""SR04 real git commit review trace extractor.

Extracts real, uncherry-picked repository change-review sessions directly from a
git repository's commit history at a pinned release tag or commit SHA:
  - Short single-file (k=1) fixes, medium (k=2..4) reviews, and multi-file (k>=5)
    refactors are ALL preserved intact with zero synthetic fixed-k sampling.
  - Every session begins cold (fresh archive open, cold bank / DDict / chunk index).
  - Exact 3-line-context diff hunks are mapped cleanly to verified UTF-8 byte spans
    in the pinned snapshot `ref`.
"""

from __future__ import annotations

from collections import Counter
import difflib
import hashlib
import subprocess
from pathlib import Path


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _git(repo_dir: Path, *args: str) -> bytes:
    proc = subprocess.run(
        ["git", "-C", str(repo_dir), *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return proc.stdout


def _batch_read_blobs(repo_dir: Path, specs: list[str]) -> dict[str, bytes]:
    """Read many git objects in one `git cat-file --batch` invocation."""
    unique = list(dict.fromkeys(specs))
    if not unique:
        return {}
    out: dict[str, bytes] = {}
    with subprocess.Popen(
        ["git", "-C", str(repo_dir), "cat-file", "--batch"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as proc:
        assert proc.stdin is not None and proc.stdout is not None
        payload = ("\n".join(unique) + "\n").encode("utf-8")
        proc.stdin.write(payload)
        proc.stdin.close()

        for spec in unique:
            header = proc.stdout.readline()
            if not header:
                break
            parts = header.decode("utf-8", errors="replace").strip().split()
            if len(parts) >= 2 and parts[1] == "missing":
                continue
            if len(parts) < 3:
                continue
            size = int(parts[2])
            data = proc.stdout.read(size)
            _ = proc.stdout.read(1)  # trailing LF
            if len(data) == size:
                out[spec] = data
        proc.wait()
    return out


def _line_offsets(lines: list[bytes]) -> list[int]:
    offs = [0]
    for ln in lines:
        offs.append(offs[-1] + len(ln))
    return offs


def _project_line_ranges(
    mid_lines: list[bytes],
    ref_lines: list[bytes],
    mid_ranges: list[tuple[int, int]],
) -> list[tuple[int, int]]:
    """Project line intervals [lo, hi) from commit `mid` to surviving lines in `ref`."""
    if not mid_ranges or not ref_lines:
        return []
    sm = difflib.SequenceMatcher(None, mid_lines, ref_lines, autojunk=False)
    blocks = sm.get_matching_blocks()
    # Map every line index in mid_lines to its corresponding or nearest line index in ref_lines
    mid_to_ref: list[int] = [0] * (len(mid_lines) + 1)
    prev_a, prev_b = 0, 0
    for a, b, sz in blocks:
        gap_a = max(1, a - prev_a)
        gap_b = b - prev_b
        for i in range(prev_a, a):
            frac = (i - prev_a) / gap_a
            mid_to_ref[i] = min(len(ref_lines), prev_b + int(round(frac * gap_b)))
        for k in range(sz):
            mid_to_ref[a + k] = b + k
        prev_a, prev_b = a + sz, b + sz
    mid_to_ref[len(mid_lines)] = len(ref_lines)

    out: list[tuple[int, int]] = []
    for lo, hi in mid_ranges:
        lo_c = max(0, min(lo, len(mid_lines)))
        hi_c = max(lo_c, min(hi, len(mid_lines)))
        r_lo = max(0, min(mid_to_ref[lo_c], len(ref_lines) - 1))
        r_hi = max(r_lo + 1, min(mid_to_ref[hi_c], len(ref_lines)))
        if r_lo < r_hi:
            out.append((r_lo, r_hi))
    return out


def extract_commit_file_hunks(
    old_bytes: bytes,
    mid_bytes: bytes,
    ref_bytes: bytes,
    *,
    context_lines: int = 3,
) -> list[tuple[int, int]]:
    """Return sorted disjoint non-empty byte ranges [start, end) in ref_bytes
    representing the 3-line-context diff hunks of (old_bytes -> mid_bytes)."""
    if not ref_bytes or old_bytes == mid_bytes:
        return []
    old_lines = old_bytes.splitlines(keepends=True)
    mid_lines = mid_bytes.splitlines(keepends=True)
    sm = difflib.SequenceMatcher(None, old_lines, mid_lines, autojunk=False)
    mid_line_ranges: list[tuple[int, int]] = []
    for group in sm.get_grouped_opcodes(context_lines):
        lo = group[0][3]
        hi = group[-1][4]
        if lo == hi:
            # Pure deletion inside mid: anchor at a small surrounding context span
            lo = max(0, lo - context_lines)
            hi = min(len(mid_lines), hi + context_lines)
        if lo < hi:
            mid_line_ranges.append((lo, hi))
    if not mid_line_ranges:
        return []

    if mid_bytes == ref_bytes:
        ref_lines = mid_lines
        ref_line_ranges = mid_line_ranges
    else:
        ref_lines = ref_bytes.splitlines(keepends=True)
        ref_line_ranges = _project_line_ranges(mid_lines, ref_lines, mid_line_ranges)

    offs = _line_offsets(ref_lines)
    byte_spans: list[tuple[int, int]] = []
    for r_lo, r_hi in ref_line_ranges:
        s = offs[r_lo]
        e = offs[r_hi]
        if 0 <= s < e <= len(ref_bytes):
            byte_spans.append((s, e))
    if not byte_spans:
        return []

    # Merge overlapping or adjacent byte spans within the file
    byte_spans.sort()
    merged: list[tuple[int, int]] = [byte_spans[0]]
    for s, e in byte_spans[1:]:
        if s <= merged[-1][1]:
            if e > merged[-1][1]:
                merged[-1] = (merged[-1][0], e)
        else:
            merged.append((s, e))
    return merged


def extract_git_review_trace(
    repo_dir: Path,
    ref: str,
    *,
    extensions: tuple[str, ...],
    path_prefixes: tuple[str, ...] = (),
    exclude_substrings: tuple[str, ...] = (),
    max_commits: int = 350,
    min_file_bytes: int = 512,
    max_file_bytes: int = 16384,
    max_archive_files: int = 48,
    max_sessions: int = 150,
    context_lines: int = 3,
) -> tuple[dict[str, bytes], list[dict], dict]:
    """Extract a real repository snapshot archive and intact commit-review session trace.

    Returns:
      files    : dict[path, bytes] at `ref` (sorted deterministically by path)
      sessions : list of dicts {session_id, commit, parent, k_files, n_hunks, raw_bytes, visits}
      meta     : provenance metadata dict (resolved_sha, counts, k_histogram)
    """
    resolved_sha = _git(repo_dir, "rev-parse", f"{ref}^{{commit}}").decode("utf-8").strip()

    # 1. Enumerate qualifying files at `ref` via git ls-tree
    ls_out = _git(repo_dir, "ls-tree", "-r", "-l", resolved_sha).decode("utf-8", errors="replace")
    candidate_paths: set[str] = set()
    for line in ls_out.splitlines():
        if "\t" not in line:
            continue
        meta_part, path = line.split("\t", 1)
        fields = meta_part.split()
        if len(fields) < 4 or fields[1] != "blob" or fields[3] == "-":
            continue
        sz = int(fields[3])
        if not (min_file_bytes <= sz <= max_file_bytes):
            continue
        if extensions and not path.endswith(extensions):
            continue
        if path_prefixes and not any(path.startswith(pfx) for pfx in path_prefixes):
            continue
        if exclude_substrings and any(ex in path for ex in exclude_substrings):
            continue
        candidate_paths.add(path)

    # 2. Walk recent non-merge commits and collect per-commit modified qualifying files
    log_raw = _git(
        repo_dir,
        "log",
        "--no-merges",
        "--no-renames",
        f"--max-count={max_commits}",
        "--format=COMMIT\t%H\t%P",
        "--name-status",
        resolved_sha,
    ).decode("utf-8", errors="replace")

    commits_raw: list[tuple[str, str, list[str]]] = []
    cur_sha = ""
    cur_parent = ""
    cur_files: list[str] = []
    for line in log_raw.splitlines():
        if line.startswith("COMMIT\t"):
            if cur_sha and cur_parent and cur_files:
                commits_raw.append((cur_sha, cur_parent, sorted(set(cur_files))))
            parts = line.split("\t")
            cur_sha = parts[1]
            parents = parts[2].split() if len(parts) >= 3 else []
            cur_parent = parents[0] if len(parents) == 1 else ""
            cur_files = []
        elif cur_sha and cur_parent and "\t" in line:
            st, rest = line.split("\t", 1)
            if st == "M" and rest in candidate_paths:
                cur_files.append(rest)
    if cur_sha and cur_parent and cur_files:
        commits_raw.append((cur_sha, cur_parent, sorted(set(cur_files))))

    # 3. Validate UTF-8 on referenced candidate files at `ref`
    all_touched = sorted({p for _, _, fs in commits_raw for p in fs})
    ref_specs = [f"{resolved_sha}:{p}" for p in all_touched]
    ref_blobs_raw = _batch_read_blobs(repo_dir, ref_specs)
    valid_ref_blobs: dict[str, bytes] = {}
    for p in all_touched:
        data = ref_blobs_raw.get(f"{resolved_sha}:{p}")
        if data is None or not (min_file_bytes <= len(data) <= max_file_bytes):
            continue
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        valid_ref_blobs[p] = data

    # Filter commit file lists to valid UTF-8 snapshot files
    commits_clean: list[tuple[str, str, list[str]]] = []
    for sha, par, fs in commits_raw:
        vfs = [p for p in fs if p in valid_ref_blobs]
        if vfs:
            commits_clean.append((sha, par, vfs))

    # 4. Deterministic zero-cherry-picking archive set selection:
    #    Grow archive_set chronologically backwards from `ref` without splitting commits,
    #    then retain EVERY intact commit in the window whose qualifying files lie inside archive_set.
    archive_set: set[str] = set()
    for _, _, vfs in commits_clean:
        new_union = archive_set | set(vfs)
        if len(new_union) <= max_archive_files:
            archive_set = new_union
        if len(archive_set) == max_archive_files:
            break

    intact_commits = [
        (sha, par, vfs)
        for sha, par, vfs in commits_clean
        if all(p in archive_set for p in vfs)
    ]

    # 5. Batch-read parent & commit blobs for all intact commits
    obj_specs: list[str] = []
    for sha, par, vfs in intact_commits:
        for p in vfs:
            obj_specs.append(f"{par}:{p}")
            obj_specs.append(f"{sha}:{p}")
    hist_blobs = _batch_read_blobs(repo_dir, obj_specs)

    sessions: list[dict] = []
    for sha, par, vfs in intact_commits:
        visits: list[tuple[str, int, int]] = []
        touched_files: set[str] = set()
        for p in vfs:
            old_b = hist_blobs.get(f"{par}:{p}")
            mid_b = hist_blobs.get(f"{sha}:{p}")
            ref_b = valid_ref_blobs[p]
            if old_b is None or mid_b is None:
                continue
            spans = extract_commit_file_hunks(old_b, mid_b, ref_b, context_lines=context_lines)
            for s, e in spans:
                visits.append((p, s, e))
                touched_files.add(p)
        if not visits:
            continue
        raw_bytes = sum(e - s for _, s, e in visits)
        sessions.append(
            {
                "session_id": f"c{len(sessions):03d}_{sha[:10]}",
                "commit": sha,
                "parent": par,
                "k_files": len(touched_files),
                "n_hunks": len(visits),
                "raw_bytes": raw_bytes,
                "visits": visits,
            }
        )
        if len(sessions) >= max_sessions:
            break

    files = {p: valid_ref_blobs[p] for p in sorted(archive_set)}
    k_hist = Counter(s["k_files"] for s in sessions)
    meta = {
        "ref": ref,
        "resolved_sha": resolved_sha,
        "n_files": len(files),
        "total_raw_bytes": sum(len(b) for b in files.values()),
        "n_commits_scanned": len(commits_raw),
        "n_sessions": len(sessions),
        "n_k1_sessions": k_hist.get(1, 0),
        "n_k2_4_sessions": sum(v for k, v in k_hist.items() if 2 <= k <= 4),
        "n_k5p_sessions": sum(v for k, v in k_hist.items() if k >= 5),
        "k_histogram": {str(k): v for k, v in sorted(k_hist.items())},
        "files_sha256": {p: sha256_hex(b) for p, b in files.items()},
    }
    return files, sessions, meta


def write_sessions_tsv(path: Path, sessions: list[dict]) -> None:
    lines: list[str] = []
    for sess in sessions:
        sid = sess["session_id"]
        for fn, s, e in sess["visits"]:
            lines.append(f"{sid}\t{fn}\t{s}\t{e}\n")
    path.write_text("".join(lines), encoding="utf-8")
