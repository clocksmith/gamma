"""Build the standalone WWX hybrid. Optionally check fixtures and replay inputs."""
import argparse
import gzip
import hashlib
import json
import lzma
import os
from pathlib import Path
import platform
import random
import subprocess
from tempfile import TemporaryDirectory, TemporaryFile
import time
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BUILD = ROOT / "build" / "hybrid"
DIGEST = "c87eac2a8a699b5cb570a28845528ffc86711ece6aca9f50ed6ddd706dc3f69d"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def package(code, binary):
    path = BUILD / "source.zip"
    make = b"wwx_beat: wwx_beat.c\n\t$(CC) -O3 -std=c11 $< -lm -o $@\n"
    with ZipFile(path, "w") as out:
        for name, data in [("wwx_beat.c", code), ("Makefile", make)]:
            out.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED, compresslevel=9)
    packed = lzma.compress(binary.read_bytes(), preset=9)
    return dict(zip_source_and_makefile=path.stat().st_size,
                zip_sha256=sha(path.read_bytes()), xz9_executable_bytes=len(packed))


def build(sanitize):
    first = subprocess.run(
        ["patch", "-s", "-f", "-o", "-", "wwx_beat_part1.c"], cwd=ROOT,
        input=(ROOT / "codex/part1.patch").read_bytes(), capture_output=True, check=True,
    ).stdout
    code = first + (HERE / "wwx_beat_part2.c").read_bytes()
    if sha(code) != DIGEST:
        raise ValueError("Source changed. Review the hybrid before reusing its results.")
    BUILD.mkdir(parents=True, exist_ok=True)
    src = BUILD / "wwx_beat.c"
    src.write_bytes(code)
    binary = BUILD / ("checked" if sanitize else "wwx_beat")
    flags = ["-O3", "-std=c11", "-Wall", "-Wextra", "-Wpedantic", "-Werror"]
    if sanitize:
        flags += ["-O1", "-fsanitize=undefined", "-fno-sanitize-recover=all"]
    cc = os.environ.get("CC", "cc")
    subprocess.run([cc, *flags, str(src), "-lm", "-o", str(binary)], check=True)
    print(json.dumps(dict(source_sha256=sha(code), source_bytes=len(code),
                          source_gzip_bytes=len(gzip.compress(code, 9, mtime=0)),
                          binary_bytes=binary.stat().st_size, flags=flags,
                          compiler=subprocess.check_output([cc, "--version"], text=True).splitlines()[0],
                          machine=platform.machine(),
                          package=None if sanitize else package(code, binary))), flush=True)
    return binary


def timed(cmd):
    # File backed stderr keeps wait4 independent of pipe buffer size.
    with TemporaryFile() as err:
        start = time.perf_counter()
        with subprocess.Popen(cmd, stderr=err) as proc:
            _, status, usage = os.wait4(proc.pid, 0)
            proc.returncode = os.waitstatus_to_exitcode(status)
        elapsed = time.perf_counter() - start
        if proc.returncode:
            err.seek(0)
            raise RuntimeError(err.read().decode(errors="replace"))
    scale = 1 if platform.system() == "Darwin" else 1024
    return dict(seconds=round(elapsed, 3), peak_rss_bytes=usage.ru_maxrss * scale)


def replay(binary, src, modes, check=False):
    original = src.read_bytes()
    sizes = {}
    with TemporaryDirectory() as work:
        tmp = Path(work)
        for mode in modes:
            arc, back = tmp / mode, tmp / (mode + ".out")
            cmd = [binary, "c", *([] if mode == "auto" else ["--" + mode]), src]
            enc = timed([*cmd, arc])
            dec = timed([binary, "d", arc, back])
            if back.read_bytes() != original:
                raise ValueError(f"{src} {mode} failed reconstruction")
            data = arc.read_bytes()
            sizes[mode] = len(data)
            again = tmp / (mode + ".again")
            repeat = timed([*cmd, again])
            if data != again.read_bytes():
                raise ValueError(f"{src} {mode} inconsistent archive")
            if check:
                for suffix, bad in [("truncated", data[:-1]), ("version", data[:4]+b"\x06"+data[5:])]:
                    case = tmp / (mode + suffix)
                    case.write_bytes(bad)
                    out = tmp / (case.name + ".out")
                    test = subprocess.run([binary, "d", case, out], capture_output=True, timeout=30)
                    if test.returncode != 1 or out.exists() or b"Damaged archive" not in test.stderr:
                        raise ValueError(f"Failed rejection check: {case.name}")
            print(json.dumps(dict(input=src.name, input_sha256=sha(original), mode=mode,
                                  archive_sha256=sha(data), archive_bytes=len(data),
                                  encode=enc, decode=dec, repeat_encode=repeat,
                                  exact=True, deterministic=True)), flush=True)
        if len(sizes) == 3 and sizes["auto"] != min(sizes["raw"], sizes["wrt"]):
            raise ValueError("Automatic selection did not choose the smaller archive")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--sanitize", action="store_true", help="enable UndefinedBehaviorSanitizer")
    ap.add_argument("--mode", choices=("auto", "raw", "wrt"))
    ap.add_argument("inputs", type=Path, nargs="*")
    args = ap.parse_args()
    binary = build(args.sanitize)
    modes = ["raw", "wrt", "auto"]
    if args.check:
        fixtures = {
            "empty": b"", "one": b"a", "bytes": bytes(range(256))*8,
            "noise": random.Random(41).randbytes(4096),
            "nested": b'<page><text a=">">[[x|X]] \xc3\xa9\n{{abc}}<p/></text></page>\n'*128,
            "tokens": b" ".join(f"word{chr(97+i//26)}{chr(97+i%26)}".encode()
                               for i in range(260))*16,
        }
        with TemporaryDirectory() as work:
            for name, contents in fixtures.items():
                src = Path(work) / name
                src.write_bytes(contents)
                replay(binary, src, modes, check=True)
    for src in args.inputs:
        replay(binary, src, [args.mode] if args.mode else modes)


if __name__ == "__main__":
    main()
