"""Sealed UCI HAR holdout. Only the post-validation scorer may call load()."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

OUTER_SHA256 = "c00b803081a5c797cd5e4b83700a9810b38d53d9d84e01917e090e1fdbc81031"
INNER = "UCI HAR Dataset.zip"
MEMBERS = tuple(f"UCI HAR Dataset/test/{key}_test.txt" for key in ("X", "y", "subject"))
MANIFEST = Path(__file__).with_name("manifest.json")


def _archive(path):
    data = Path(path).read_bytes()
    if sha256(data).hexdigest() != OUTER_SHA256:
        raise ValueError("Unexpected UCI HAR outer archive SHA-256")
    with ZipFile(BytesIO(data)) as outer:
        return ZipFile(BytesIO(outer.read(INNER)))


def _manifest(archive):
    # getinfo uses only the inner central directory.
    metadata = {}
    for name in MEMBERS:
        info = archive.getinfo(name)
        metadata[name] = {"crc32": f"{info.CRC:08x}", "bytes": info.file_size}
    spec = {
        "outer_sha256": OUTER_SHA256,
        "inner": INNER,
        "members": metadata,
        "rows": "All official test rows in file order without exclusions",
        "features": 561,
        "prediction": "One shared six-way classifier with original one-based IDs",
        "groups": {"motion": [1, 2, 3], "posture": [4, 5, 6]},
    }
    return (json.dumps(spec, indent=2, sort_keys=True) + "\n").encode("utf-8")


def _verify(expected):
    if MANIFEST.read_bytes() != expected:
        raise ValueError("Holdout manifest does not match the pinned archive and case specification")


def load(path):
    """Return X (n, 561) float64, y (n,) and subject (n,) int64 in source order."""
    with _archive(path) as archive:
        _verify(_manifest(archive))
        import numpy as np

        def read(name, dtype):
            with archive.open(name) as stream:
                return np.loadtxt(stream, dtype=dtype, ndmin=2)

        X = read(MEMBERS[0], np.float64)
        y = read(MEMBERS[1], np.int64)
        subject = read(MEMBERS[2], np.int64)
    if not len(X) or X.shape[1] != 561 or y.shape != subject.shape or y.shape != (len(X), 1):
        raise ValueError("Unexpected UCI HAR test dimensions")
    return X, y[:, 0], subject[:, 0]


def main():
    parser = argparse.ArgumentParser(description="Verify or regenerate the manifest without opening test members.")
    parser.add_argument("path", type=Path, help="Outer har.zip")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="Regenerate manifest.json")
    mode.add_argument("--verify", action="store_true", help="Verify manifest.json (default)")
    args = parser.parse_args()
    with _archive(args.path) as archive:
        expected = _manifest(archive)
    if args.write:
        MANIFEST.write_bytes(expected)
    _verify(expected)
    print(sha256(expected).hexdigest(), MANIFEST.name)


if __name__ == "__main__":
    main()
