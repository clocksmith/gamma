"""Fetch pinned source tarballs without installing or extracting their contents."""

import difflib
import hashlib
import io
import json
import sys
import tarfile
import urllib.request
from pathlib import Path

PACKAGES = [
    ("pytest", "8.3.5", "8.4.0"),
    ("Django", "5.1", "5.2"),
    ("Sphinx", "7.4.7", "8.0.2"),
]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fetch(url):
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read()


def source(name, version, dest):
    cache = dest / f"{name}-{version}.tar.gz"
    key = cache.name
    pins = Path(__file__).with_name("sources.json")
    if pins.exists():
        pin = json.loads(pins.read_text())[key]
    else:
        rows = json.loads(fetch(f"https://pypi.org/pypi/{name}/{version}/json"))["urls"]
        (row,) = [r for r in rows if r["packagetype"] == "sdist"]
        pin = dict(url=row["url"], sha256=row["digests"]["sha256"])
    raw = cache.read_bytes() if cache.exists() else fetch(pin["url"])
    if digest(raw) != pin["sha256"]:
        raise ValueError(key)
    cache.write_bytes(raw)
    files = {}
    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        for member in tar:
            if member.isfile() and member.name.endswith((".py", ".rst")):
                path = member.name.split("/", 1)[1]
                files[path] = tar.extractfile(member).read()
    return files, pin


def corpus(dest):
    dest.mkdir(parents=True, exist_ok=True)
    pins = {}
    for name, before, after in PACKAGES:
        a, pins[f"{name}-{before}.tar.gz"] = source(name, before, dest)
        b, pins[f"{name}-{after}.tar.gz"] = source(name, after, dest)
        group = {}
        for path in sorted(a.keys() & b.keys(), key=lambda k: digest(k.encode())):
            data = b[path]
            if not 512 <= len(data) <= 8192 or a[path] == data:
                continue
            try:
                data.decode()
            except UnicodeError:
                continue
            lines = data.splitlines(keepends=True)
            diff = difflib.SequenceMatcher(
                None, a[path].splitlines(keepends=True), lines
            )
            for hunk in diff.get_grouped_opcodes(3):
                start = sum(map(len, lines[: hunk[0][3]]))
                end = sum(map(len, lines[: hunk[-1][4]]))
                if start < end:
                    group[path] = (data, start, end)
                    break
            if len(group) == 12:
                break
        yield name, group
    (dest / "sources.json").write_text(json.dumps(pins, indent=2) + "\n")


if __name__ == "__main__":
    for name, group in corpus(Path(sys.argv[1])):
        print(name, len(group), sum(len(x) for x, _, _ in group.values()), flush=True)
