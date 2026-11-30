"""Materialize, independently decode and account for a random-access collection."""

import ctypes
import ctypes.util
import hashlib
import struct
from pathlib import Path
from shutil import which
from functools import lru_cache


def u16(i):
    return struct.pack(">H", i)


def u32(i):
    return struct.pack(">I", i)


def dictionary_blob(entries):
    return b"".join(u16(len(entry)) + entry for entry in entries)


def dict_id(entries):
    return hashlib.sha256(dictionary_blob(entries)).digest()


def frame(sequence, positions, width):
    out = bytearray()
    remainder = bits = 0
    for sym in sequence:
        if sym >= 0:
            code, n = positions[sym], width
        else:
            if not -256 <= sym <= -1:
                raise ValueError("invalid escaped byte")
            code, n = -sym - 1, width + 8  # ESC = 0, followed by its literal
        remainder = (remainder << n) | code
        bits += n
        while bits >= 8:
            bits -= 8
            out.append(remainder >> bits)
            remainder &= (1 << bits) - 1
    if bits:
        out.append(remainder << (8 - bits))
    return bytes(out)


def directory(names, raw, frames):
    if len(set(names)) != len(names) or not (len(names) == len(raw) == len(frames)):
        raise ValueError("file identity count")
    parts, pos = [], 0
    for name, data, packed in zip(names, raw, frames):
        label = name.encode("utf8")
        parts += [u16(len(label)), label, u32(len(data)), u32(pos)]
        pos += len(packed)
    return b"".join(parts) + u32(pos)


def header(mode, files, entries):
    return b"SBX1" + bytes([mode]) + u16(files) + u16(entries)


def read_archive(archive, installed=()):
    """Index and return a fresh, per-file decoder; do not consult encoder plans."""
    offset = 0

    def take(n):
        nonlocal offset
        offset += n
        if offset > len(archive):
            raise ValueError("truncated archive")
        return archive[offset - n:offset]

    def integer(n):
        return int.from_bytes(take(n), "big")

    if take(4) != b"SBX1":
        raise ValueError("wrong archive")
    mode, count, slots = integer(1), integer(2), integer(2)
    if mode == 0:
        local = [take(integer(2)) for _ in range(slots)]
    elif mode == 1:
        if take(32) != dict_id(installed):
            raise ValueError("wrong installed vocabulary")
        n = max(1, ((len(installed) - 1).bit_length() + 7) // 8)
        local = [installed[integer(n)] for _ in range(slots)]
    elif mode == 2 and slots == 0:
        local = []
    else:
        raise ValueError("unknown mode")
    if len(set(local)) != len(local) or b"" in local:
        raise ValueError("invalid local vocabulary")
    names, lengths, starts = [], [], []
    for _ in range(count):
        names.append(take(integer(2)).decode("utf8"))
        lengths.append(integer(4))
        starts.append(integer(4))
    end = integer(4)
    starts.append(end)
    if len(set(names)) != count or starts[0] != 0 or starts != sorted(starts) or end != len(archive) - offset:
        raise ValueError("invalid directory")
    width = max(1, slots.bit_length())

    def read(i):
        pos, stop = offset + starts[i], offset + starts[i + 1]
        if mode == 2:
            return zdecode(archive[pos:stop], lengths[i])
        acc = bits = 0

        def readbits(n):
            nonlocal pos, acc, bits
            while bits < n:
                if pos == stop:
                    raise ValueError("truncated frame")
                acc = (acc << 8) | archive[pos]
                bits += 8
                pos += 1
            bits -= n
            value = acc >> bits
            acc &= (1 << bits) - 1
            return value

        output = bytearray()
        while len(output) < lengths[i]:
            token = readbits(width)
            if token == 0:
                output.append(readbits(8))
            elif token <= slots:
                output.extend(local[token - 1])
            else:
                raise ValueError("invalid token")
        if len(output) != lengths[i] or pos != stop or acc != 0:
            raise ValueError("noncanonical length or trailing bits")
        return bytes(output)

    return names, read


def check(blob, names, raw, vocab=()):
    labels, read = read_archive(blob, vocab)
    if labels != list(names):
        raise AssertionError("file labels mismatch")
    for i in reversed(range(len(names))):
        if read(i) != raw[i]:
            raise AssertionError(f"roundtrip mismatch at {labels[i]}")


def score(names, raw, entries, ids, parses):
    if len(raw) != len(parses) or len(set(ids)) != len(ids) or any(i < 0 or i >= len(entries) for i in ids):
        raise ValueError("invalid plan")
    width = max(1, len(ids).bit_length())
    positions = {sym: idx for idx, sym in enumerate(ids, 1)}
    frames = [frame(sequence, positions, width) for sequence in parses]
    table = directory(names, raw, frames)
    payload = b"".join(frames)
    gid_width = max(1, ((len(entries) - 1).bit_length() + 7) // 8)
    local = tuple(entries[i] for i in ids)
    maps = (dictionary_blob(local), dict_id(entries) + b"".join(i.to_bytes(gid_width, "big") for i in ids))
    results = {}
    for mode, name in enumerate(("standalone", "installed")):
        blob = header(mode, len(raw), len(ids)) + maps[mode] + table + payload
        check(blob, names, raw, entries)
        results[name + "_bytes"] = len(blob)
        results[name + "_dictionary_bytes"] = len(maps[mode])
        results[name + "_sha256"] = hashlib.sha256(blob).hexdigest()
    ids_count = sum(map(len, parses))
    escaped = sum(sum(id_ < 0 for id_ in p) for p in parses)
    bits = ids_count * width + escaped * 8
    return dict(results, tokens=ids_count + escaped, emitted_ids=ids_count, escaped_bytes=escaped,
                file_count=len(raw), raw_bytes=sum(map(len, raw)), entries_including_escape=len(ids) + 1,
                active_data_entries=len({s for p in parses for s in p if s >= 0}), id_width=width,
                directory_bytes=len(table), header_bytes=9, frame_bytes=len(payload), payload_bits=bits,
                file_padding_bits=8 * len(payload) - bits, frames_bytes=[len(f) for f in frames],
                per_file_tokens=[len(p) + sum(x < 0 for x in p) for p in parses])


@lru_cache(maxsize=1)
def zlib():
    library = ctypes.util.find_library("zstd")
    if not library and which("zstd"):
        candidate = Path(which("zstd")).resolve().parent.parent / "lib/libzstd.dylib"
        if candidate.exists():
            library = str(candidate)
    z = ctypes.CDLL(library or "libzstd.so.1")
    size, ptr = ctypes.c_size_t, ctypes.c_void_p
    for name, signature, result in [
        ("ZSTD_compressBound", [size], size), ("ZSTD_compress", [ptr, size, ptr, size, ctypes.c_int], size),
        ("ZSTD_decompress", [ptr, size, ptr, size], size), ("ZSTD_isError", [size], ctypes.c_uint),
        ("ZSTD_versionString", [], ctypes.c_char_p),
    ]:
        func = getattr(z, name)
        func.argtypes, func.restype = signature, result
    return z


def zcode(data, level):
    z = zlib()
    buf = ctypes.create_string_buffer(z.ZSTD_compressBound(len(data)))
    n = z.ZSTD_compress(buf, len(buf), data, len(data), level)
    if z.ZSTD_isError(n):
        raise ValueError("zstd compression failed")
    return buf.raw[:n]


def zdecode(data, length):
    z = zlib()
    buf = ctypes.create_string_buffer(max(1, length))
    n = z.ZSTD_decompress(buf, len(buf), data, len(data))
    if z.ZSTD_isError(n) or n != length:
        raise ValueError("zstd decompression failed")
    return buf.raw[:n]


def zstd_score(names, raw, level):
    frames = [zcode(data, level) for data in raw]
    table = directory(names, raw, frames)
    blob = header(2, len(raw), 0) + table + b"".join(frames)
    check(blob, names, raw)
    return dict(archive_bytes=len(blob), frame_bytes=sum(map(len, frames)), directory_bytes=len(table),
                header_bytes=9, frames_bytes=list(map(len, frames)), sha256=hashlib.sha256(blob).hexdigest(),
                zstd_version=zlib().ZSTD_versionString().decode(), level=level)
