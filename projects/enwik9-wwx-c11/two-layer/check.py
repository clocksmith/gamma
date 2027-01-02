#!/usr/bin/env python3
"""Check the two-layer build on generated inputs. Python 3.9+, a C11 compiler, libm.

Run from the collection folder after `python3 assemble.py`. It builds an optimized
binary and an undefined-behaviour-sanitizer binary, round-trips each fixture in
every mode with both, checks that encoding is deterministic, and feeds damaged
archives to the decoder, which must refuse them within the time limit.
"""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import random
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "build" / "two-layer" / "wwx_beat.c"
CC = os.environ.get("CC", "cc")
LIMIT = 60


def fixtures():
    rng = random.Random(2027)
    page = ('\n  <page>\n    <title>Entry {0}</title>\n    <id>{0}</id>\n    <revision>\n'
            '      <timestamp>2006-01-01T00:00:00Z</timestamp>\n      <text xml:space="preserve">'
            "A [[Word|word]] {{{{cite}}}} http://www.example.org &amp; na\u00efve \u6771\u4eac "
            "[[Category:Sample {1}]]</text>\n    </revision>\n  </page>")
    words = [b"the", b"The", b"THE", b"page", b" ", b"  ", b"\n", b"[[", b"]]", b"{{", b"}}",
             b"http://", b"http://www.", b"&quot;", b"(", b'"', b"$", b"9", b"\x00", b"\x03",
             b"\xc3\xa9", b"aB", b"x"]
    yield "empty", b""
    yield "one", b"A"
    yield "all-bytes", bytes(range(256)) * 8
    yield "noise", rng.randbytes(40000)
    yield "zeros", b"\x00" * 70000
    yield "runs", b"".join(b"\x00" * rng.randint(1, 3000) + bytes([rng.randrange(256)]) for _ in range(40))
    yield "period", b"abc" * 20000 + b"X" + b"abc" * 500
    yield "tokens", b"".join(rng.choice(words) for _ in range(12000))
    yield "wiki", "".join(page.format(i, i % 17) for i in range(300)).encode()
    yield "crlf", "".join(page.format(i, i % 5) for i in range(100)).replace("\n", "\r\n").encode()
    yield "long-line", b"x" * 5000 + b"\n" + b"y" * 70000


def build(out, *flags):
    subprocess.run([CC, "-std=c11", *flags, str(SRC), "-lm", "-o", str(out)], check=True)


def run(cmd):
    try:
        p = subprocess.run(cmd, capture_output=True, timeout=LIMIT)
        return p.returncode, p.stderr.decode(errors="replace")
    except subprocess.TimeoutExpired:
        return None, "timeout"


def roundtrip(job):
    binary, name, data, mode, tmp = job
    base = Path(tmp) / f"{binary.name}-{name}-{mode or 'auto'}"
    src, arc, back, arc2 = (base.with_suffix(s) for s in (".in", ".wwb", ".out", ".again"))
    src.write_bytes(data)
    flags = [mode] if mode else []
    for cmd, out in (([str(binary), "c", *flags, str(src), str(arc)], arc),
                     ([str(binary), "d", str(arc), str(back)], back),
                     ([str(binary), "c", *flags, str(src), str(arc2)], arc2)):
        rc, err = run(cmd)
        if rc != 0:
            return f"{base.name}: exit {rc} {err.strip()[-200:]}"
    if back.read_bytes() != data:
        return f"{base.name}: decoded bytes differ"
    if arc.read_bytes() != arc2.read_bytes():
        return f"{base.name}: encoding is not deterministic"
    return None


def damaged(arc):
    rng = random.Random(7)
    yield "truncated", arc[: len(arc) // 2]
    yield "header-only", arc[:9]
    yield "trailing-byte", arc + b"\x00"
    yield "wrong-revision", arc[:4] + bytes([arc[4] ^ 0x04]) + arc[5:]
    # Raw length 2^40 in the first varint; the stated length must be refused.
    yield "huge-length", arc[:5] + b"\x80\x80\x80\x80\x80\x20" + arc[5:]
    for i in range(12):
        b = bytearray(arc)
        b[rng.randrange(5, len(b))] ^= 1 << rng.randrange(8)
        yield f"flip-{i}", bytes(b)


def refuse(job):
    binary, name, data, original, tmp = job
    path = Path(tmp) / f"bad-{binary.name}-{name}.wwb"
    out = path.with_suffix(".out")
    path.write_bytes(data)
    rc, err = run([str(binary), "d", str(path), str(out)])
    if rc is None:
        return f"{name}: decoder ran past {LIMIT}s"
    if rc == 0 and out.read_bytes() != original:
        return f"{name}: accepted and returned different bytes"
    if rc not in (0, 1):
        return f"{name}: exit {rc} {err.strip()[-200:]}"
    return None


def main():
    if not SRC.exists():
        sys.exit("Run python3 assemble.py first")
    with tempfile.TemporaryDirectory() as tmp:
        fast, checked = Path(tmp) / "fast", Path(tmp) / "ubsan"
        build(fast, "-O2", "-Wall", "-Wextra", "-Wpedantic", "-Werror")
        build(checked, "-O1", "-g", "-fsanitize=undefined", "-fno-sanitize-recover=all")
        cases = list(fixtures())
        jobs = [(b, n, d, m, tmp) for b in (fast, checked) for n, d in cases
                for m in (None, "--raw", "--wrt")]
        sample = "".join(f"<p>{i} words and more words</p>\n" for i in range(800)).encode()
        (Path(tmp) / "s.in").write_bytes(sample)
        subprocess.run([str(fast), "c", "--wrt", str(Path(tmp) / "s.in"), str(Path(tmp) / "s.wwb")],
                       check=True, capture_output=True)
        arc = (Path(tmp) / "s.wwb").read_bytes()
        bad = [(b, n, d, sample, tmp) for b in (fast, checked) for n, d in damaged(arc)]
        with ThreadPoolExecutor(max(1, min(6, (os.cpu_count() or 2) - 2))) as pool:
            errors = [e for e in pool.map(roundtrip, jobs) if e]
            errors += [e for e in pool.map(refuse, bad) if e]
    print(f"{len(jobs)} round trips, {len(bad)} damaged archives, {len(errors)} failures")
    for e in errors:
        print("FAIL", e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
