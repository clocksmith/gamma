#!/usr/bin/env python3
"""Build and check WWB1 on generated inputs only. Python 3.9+, C11, libm."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import struct
import subprocess
import tempfile
import time
import zlib

ROOT = Path(__file__).resolve().parent
CC = os.environ.get("CC", "cc")


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def run(*cmd, expect=0):
    proc = subprocess.run(cmd, capture_output=True, timeout=240)
    check(proc.returncode == expect, (cmd, proc.returncode, proc.stderr.decode(errors="replace")))
    return proc.stdout


def sha(data):
    return hashlib.sha256(data).hexdigest()


def example(i):
    return (f"\n  <page>\n    <title>Entry {i}</title>\n    <id>{i}</id>\n    <revision>\n"
            f"      <id>{i+42}</id>\n      <timestamp>2006-01-01T00:00:00Z</timestamp>\n"
            f'      <contributor>\n        <username>User{i%41}</username>\n        <id>42</id>\n'
            '      </contributor>\n      <comment>testing &amp; checking</comment>\n'
            '      <text xml:space="preserve">A [[Word|word]] {{template}} www. naïve 東京 '
            f'[[Category:Sample {i%17}]]</text>\n    </revision>\n  </page>').encode()


def words(i):
    return bytes(97 + (i // (26 ** j)) % 26 for j in range(5))


def fixtures(quick):
    yield "empty", b""
    yield "one", b"\x00"
    yield "escapes", bytes(range(256)) * 4
    yield "case", (b'word Word WORD word  Word word1 word$ word" word[[ word [[ Word '
                   b'word \x00 \xffhello \xc3\xa9hello hello\xff word \n') * 200
    yield "tiers", (b" ".join(words(i) + b"abcdefghijklmnoqrstuv" for i in range(520)) + b" ") * 9
    yield "wiki", b"".join(example(i) for i in range(170))
    yield "noise", random.Random(274).randbytes(18_601)
    yield "periodic", b"\xff" * 16385 + b"\x00" * 16385
    if not quick:
        yield "xml-1M", b"".join(example(i) for i in range(3200))[:1_000_000]


# Directly verify properties that a successful round trip alone cannot prove.
PROBE = r'''
#define WWB_NO_MAIN
#include "wwx_beat.c"
#include <assert.h>
int main(void) {
    init_tables();
    for (int i = 0; i < 26; ++i) {
        assert(strlen(G_MACROS[i].str) == G_MACROS[i].len);
        assert(g_macro_by_code[G_MACROS[i].code] == i);
        assert(!g_direct_ascii[G_MACROS[i].code] && G_MACROS[i].code > ESC_NOSP);
    }
    Lexicon *lex = allocate(sizeof *lex);
    const uint8_t bad[] = "\xff" "acontamination ";
    uint8_t repeated[32 * (sizeof bad - 1)];
    for (int i = 0; i < 32; ++i)
        memcpy(repeated + i * (sizeof bad - 1), bad, sizeof bad - 1);
    build_lexicon(repeated, sizeof repeated, lex);
    assert(lex->v1_cnt == 0 && lex->v2_cnt == 0);

    size_t count = 393217, used = 0;
    uint8_t *data = allocate(count * 6 + 10000);
    for (size_t i = 0; i < count; ++i) {
        size_t n = i;
        for (int j = 0; j < 5; ++j) {
            data[used++] = (uint8_t)('a' + n % 26);
            n /= 26;
        }
        data[used++] = ' ';
    }
    for (int i = 0; i < 100; ++i) {
        memcpy(data + used, "latearrival ", 12);
        used += 12;
    }
    build_lexicon(data, used, lex);
    assert(lex_lookup(lex, "latearrival", 11) != -1);
    free(data);
    free(lex);
}
'''


def verify(tmp, quick, sanitize):
    parts = [(ROOT / f"wwx_beat_part{i}.c").read_bytes() for i in (1, 2)]
    src = (ROOT / "wwx_beat.c").read_bytes()
    check(b"".join(parts) == src, "assemble the two current halves first")
    exe = tmp / "wwx_beat"
    flags = ["-std=c11", "-Wall", "-Wextra", "-Wpedantic", "-Werror"]
    if sanitize:
        flags += ["-O1", "-g", "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
                  "-fno-sanitize-recover=all"]
        if platform.system() == "Linux":
            flags.append("-no-pie")
    else:
        flags += ["-O3", "-march=native"]
    run(CC, *flags, ROOT / "wwx_beat.c", "-lm", "-o", exe)
    (tmp / "probe.c").write_text(PROBE)
    run(CC, *flags, "-Wno-unused-function", "-I", ROOT, tmp / "probe.c", "-lm", "-o", tmp / "probe")
    run(tmp / "probe")
    report = dict(compiler=run(CC, "--version").decode().splitlines()[0],
                  host=[platform.system(), platform.machine()], flags=flags, source_sha256=sha(src),
                  binary_bytes=exe.stat().st_size, source_bytes=len(src), fixtures=[])
    for name, data in fixtures(quick):
        inp = tmp / name
        inp.write_bytes(data)
        row = dict(name=name, raw_bytes=len(data), sha256=sha(data), modes={})
        archives = {}
        for mode in ("raw", "wrt", "auto"):
            packed = tmp / (name + "." + mode)
            restored = tmp / (packed.name + ".restored")
            start = time.perf_counter()
            run(exe, "c", "--" + mode, inp, packed)
            encoded = time.perf_counter()
            run(exe, "d", packed, restored)
            stop = time.perf_counter()
            check(restored.read_bytes() == data, ("round trip failed", name, mode))
            frame = archives[mode] = packed.read_bytes()
            magic, version, chosen, reserved, size, symbols, raw_crc, crc = struct.unpack("<4sBBHIIII", frame[:24])
            check((magic, version, reserved, size) == (b"WWB1", 1, 0, len(data)), "header")
            check(raw_crc == zlib.crc32(data) and crc == zlib.crc32(frame[:20] + frame[24:]), "checksum")
            check(chosen in (0, 1) and (mode == "auto" or chosen == (mode == "wrt")), "mode")
            check(symbols == len(data) if not chosen else symbols <= len(data)*2, "symbol count")
            row["modes"][mode] = dict(bytes=len(frame), archive_sha256=sha(frame),
                                      encode_s=round(encoded-start, 6), decode_s=round(stop-encoded, 6))
        check(archives["auto"] == min([archives["raw"], archives["wrt"]], key=len), "auto mismatch")
        report["fixtures"].append(row)
    frame = (tmp / "wiki.wrt").read_bytes()
    bad = tmp / "bad"
    dst = tmp / "should-not-exist"
    cases = [frame[:i] for i in (0, 4, 23, 24, 27, len(frame)-1)]
    cases += [frame + b"!", frame[:-1] + bytes([frame[-1] ^ 1])]
    # Recompute frame CRC after damage to exercise checks past the wrapper.
    for offset, value in [(5, 9), (6, 1), (8, 2**32-1), (12, 0), (16, 0), (-1, frame[-1] ^ 2)]:
        f = bytearray(frame)
        struct.pack_into("<I" if offset in (8, 12, 16) else "B", f, offset, value)
        struct.pack_into("<I", f, 20, zlib.crc32(f[:20] + f[24:]))
        cases.append(f)
    for damaged in cases:
        bad.write_bytes(damaged)
        run(exe, "d", bad, dst, expect=1)
        check(not dst.exists(), "decoder produced output on invalid input")
    original = (tmp / "wiki").read_bytes()
    run(exe, "d", tmp / "wiki.wrt", tmp / "wiki", expect=1)
    check((tmp / "wiki").read_bytes() == original, "overwrote an existing file")
    run(exe, "c", tmp / "wiki", tmp / "repeat")
    check((tmp / "repeat").read_bytes() == (tmp / "wiki.auto").read_bytes(), "repeat mismatch")
    report.update(round_trips=len(report["fixtures"]) * 3, rejected_frames=len(cases),
                  late_vocabulary=True, utf8_boundary=True, deterministic=True)
    return report


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--quick", action="store_true", help="omit the 1 MB generated XML case")
    args.add_argument("--sanitize", action="store_true", help="build with address and UB checks")
    opts = args.parse_args()
    with tempfile.TemporaryDirectory(prefix="wwb-proof-") as folder:
        print(json.dumps(verify(Path(folder), opts.quick, opts.sanitize), indent=2))
