"""Reconstruct the frozen panel from pinned source archives, without running their code."""

import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import tarfile
import tempfile
import urllib.request
from collections import defaultdict, deque
from pathlib import Path, PurePosixPath

PANEL = Path(__file__).resolve().parent
DEFAULT_CACHE = Path.home() / ".cache" / "gamma" / "sixbit-delivery-v1"
EXCLUDED_DIRS = {
    "__fixtures__", "__mocks__", "__tests__", "benchmarks", "build", "bundles",
    "coverage", "deps", "dist", "docs", "events", "example", "examples", "extern",
    "external", "externals", "fixture", "fixtures", "generated", "licenses",
    "node_modules", "polyfills", "shader", "shaders", "spec", "specs", "test",
    "tests", "third-party", "third_party", "thirdparty", "typedefs", "types",
    "vendor", "vendored", "vendors",
}
GENERATED = re.compile(
    rb"(?:@generated\b|\bauto[- ]?generated\b|\bautomatically generated\b|"
    rb"\bthis file (?:is|was|has been) generated\b|\bdo not edit (?:this file|directly)\b|"
    rb"sourceMappingURL=|_interopRequire(?:Default|Wildcard)\()",
    re.IGNORECASE,
)
SKIP_NAME = re.compile(r"(?:^|[._-])(?:min|bundle|bundled|generated|glsl|wgsl|test|spec)(?:[._-]|$)", re.I)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def archive_integrity(path):
    with path.open("rb") as file:
        hashed = hashlib.sha512()
        for block in iter(lambda: file.read(1048576), b""):
            hashed.update(block)
    return "sha512-" + base64.b64encode(hashed.digest()).decode("ascii")


def get_archive(cache, pin, offline):
    archives = cache / "archives"
    archives.mkdir(parents=True, exist_ok=True)
    target = archives / f"{pin['package']}-{pin['version']}.tgz"
    if target.exists() and archive_integrity(target) == pin["integrity"]:
        return target
    if offline:
        raise ValueError(f"Missing or corrupt pinned archive: {target}")
    with tempfile.NamedTemporaryFile(dir=archives, delete=False) as tmp:
        temp_path = Path(tmp.name)
    try:
        with urllib.request.urlopen(pin["archive"], timeout=90) as remote, temp_path.open("wb") as local:
            shutil.copyfileobj(remote, local)
        if archive_integrity(temp_path) != pin["integrity"]:
            raise ValueError(f"Archive integrity mismatch for {pin['package']}")
        os.replace(temp_path, target)
    finally:
        temp_path.unlink(missing_ok=True)
    return target


def eligible_path(path, pin):
    parts = PurePosixPath(path)
    return (
        path.startswith(tuple(pin["prefixes"]))
        and not path.startswith(tuple(pin.get("exclude_prefixes", [])))
        and parts.suffix in {".js", ".mjs", ".cjs"}
        and not SKIP_NAME.search(parts.name)
        and not any(part.startswith(".") or part.lower() in EXCLUDED_DIRS for part in parts.parts[:-1])
    )


def eligible_bytes(data):
    if b"\0" in data or GENERATED.search(data) or max(map(len, data.splitlines()), default=0) > 450:
        return False
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    # Skip documentation-only modules. This does not parse or rewrite selected bytes.
    return bool(re.sub(rb"/\*[\s\S]*?\*/|(?m:^\s*//[^\n]*)", b"", data).strip())


def source_files(pin, cache, offline):
    local = {}
    with tarfile.open(get_archive(cache, pin, offline), "r:gz") as tar:
        license_data = tar.extractfile("package/" + pin["license_path"]).read()
        if digest(license_data) != pin["license_sha256"]:
            raise ValueError(f"License mismatch for {pin['package']}")
        pkg = json.load(tar.extractfile("package/package.json"))
        if (pkg["name"], pkg["version"]) != (pin["package"], pin["version"]):
            raise ValueError(f"Unexpected package metadata for {pin['package']}")
        for member in tar.getmembers():
            if not member.isfile() or not 128 <= member.size <= 5000 or not member.name.startswith("package/"):
                continue
            path = member.name[len("package/"):]
            if not eligible_path(path, pin):
                continue
            data = tar.extractfile(member).read()
            if eligible_bytes(data):
                key = digest(data)
                if key not in local or path < local[key][0]:
                    local[key] = (path, data)
    return local


def rank(seed, label, key):
    return digest(f"{seed}\0{label}\0{key}".encode("utf-8"))


def choose(seed, group, packages, candidates, count):
    queues = [
        deque(sorted(candidates[pkg], key=lambda key: (rank(seed, group, key), key)))
        for pkg in packages
    ]
    chosen = []
    while len(chosen) < count:
        old_count = len(chosen)
        for queue in queues:
            if queue:
                chosen.append(queue.popleft())
                if len(chosen) == count:
                    break
        if old_count == len(chosen):
            raise ValueError(f"{group} has only {old_count} eligible unique files, requires {count}")
    return chosen


def build(cache, offline):
    spec_data = (PANEL / "sources.json").read_bytes()
    spec = json.loads(spec_data)
    pins, groups, seed = spec["sources"], spec["groups"], spec["seed"]
    candidates = {}
    owners = defaultdict(list)
    seen_repos = set()
    for packages in groups.values():
        for pkg in packages:
            pin = pins[pkg]
            if pin["repository"].lower() in seen_repos:
                raise ValueError(f"Repeated upstream repository: {pkg}")
            seen_repos.add(pin["repository"].lower())
            candidates[pkg] = source_files(pin, cache, offline)
            for key in candidates[pkg]:
                owners[key].append(pkg)
    for key, packages in owners.items():
        if len(packages) > 1:
            for pkg in packages:
                del candidates[pkg][key]

    splits = {
        group: choose(seed, group, packages, candidates, 1000 if group == "train" else 100)
        for group, packages in groups.items()
    }
    known = sorted(splits["train"], key=lambda key: (rank(seed, "known", key), key))
    splits.update(known_1=known[:100], known_2=known[100:200])
    files = {}
    objects = cache / "objects"
    objects.mkdir(parents=True, exist_ok=True)
    for key in sorted(set().union(*splits.values())):
        (pkg,) = owners[key]
        path, data = candidates[pkg][key]
        target = objects / key
        if not target.exists() or target.read_bytes() != data:
            with tempfile.NamedTemporaryFile(dir=objects, delete=False) as tmp:
                tmp.write(data)
            os.replace(tmp.name, target)
        files[key] = {
            "package": pkg, "version": pins[pkg]["version"], "repository": pins[pkg]["repository"],
            "path": path, "bytes": len(data),
        }
    return {
        "schema": 1, "seed": seed, "sources_sha256": digest(spec_data),
        "eligible_unique_by_package": {pkg: len(items) for pkg, items in candidates.items()},
        "cross_repository_duplicate_hashes_excluded": sum(len(pkgs) > 1 for pkgs in owners.values()),
        "files": files, "splits": splits,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--offline", action="store_true", help="Use verified local tarballs only")
    parser.add_argument("--freeze", action="store_true", help="Create the initial manifest; refuses to overwrite it")
    args = parser.parse_args()
    manifest = build(args.cache, args.offline)
    packed = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode("utf-8")
    target = PANEL / "manifest.json"
    if args.freeze:
        with target.open("xb") as file:
            file.write(packed)
    elif target.read_bytes() != packed:
        raise ValueError("Reconstructed manifest differs from the frozen panel")
    counts = ", ".join(f"{g}={len(v)}" for g, v in manifest["splits"].items())
    print(f"{counts}\nmanifest SHA-256 {digest(packed)}")


if __name__ == "__main__":
    main()
