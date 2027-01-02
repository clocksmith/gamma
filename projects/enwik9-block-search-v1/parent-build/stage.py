"""Stage previously downloaded, pinned inputs under a fresh private directory."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
import urllib.request

IMAGE = "sha256:ef91e4b15da8323a1523adb2b371998dcd3063dae8553cc2744c178ccc065bc4"
ARCHIVE = "112f2c6f4aabcae43dd5d3fb5fc892c6fa37873d4ff0a3d34f9dc2300cb49521"


def unpack_source(tarball, dst):
    if hashlib.sha256(tarball.read_bytes()).hexdigest() != ARCHIVE:
        raise ValueError("unexpected release")
    dst.mkdir()
    with tarfile.open(tarball, "r:gz") as tar:
        for item in tar:
            if item.isdir():
                continue
            rel = PurePosixPath(item.name).relative_to("cmix-max-flex-1.2")
            if not item.isfile() or ".." in rel.parts:
                raise ValueError(item.name)
            if "prof_input" in rel.parts:
                continue
            file = dst / rel
            file.parent.mkdir(parents=True, exist_ok=True)
            with file.open("xb") as out:
                out.write(tar.extractfile(item).read())
            file.chmod(0o755 if item.mode & 0o111 else 0o644)


def toolchain(packages, dst, core, fetch=False):
    names = []
    if fetch:
        packages.mkdir(mode=0o700, exist_ok=True)
    for line in Path(__file__).with_name("packages.jsonl").read_text().splitlines():
        row = json.loads(line)
        name = row["name"] + ".deb"
        file = packages/name
        if fetch and not file.exists():
            url = "https://snapshot.ubuntu.com/ubuntu/20260927T160000Z/" + row["path"]
            with urllib.request.urlopen(url, timeout=120) as response:
                data = response.read(row["bytes"] + 1)
            if len(data) != row["bytes"] or hashlib.sha256(data).hexdigest() != row["sha256"]:
                raise ValueError(name)
            with file.open("xb") as out:
                out.write(data)
        if file.is_symlink() or file.stat().st_size != row["bytes"] or (
                hashlib.sha256(file.read_bytes()).hexdigest() != row["sha256"]):
            raise ValueError(name)
        names.append(name)
    if len(set(names)) != 138:
        raise ValueError("invalid package count")
    dst.mkdir()
    if os.getuid() == 0:
        raise ValueError("non-root user required")
    subprocess.run([
        "docker", "run", "--pull", "never", "--rm", "--network", "none", "--read-only",
        "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--user",
        f"{os.getuid()}:{os.getgid()}", "--cpuset-cpus", str(core), "--pids-limit", "192",
        "--memory", "5g", "--memory-swap", "5g", "--log-driver", "none",
        "--mount", f"type=bind,src={packages.resolve()},dst=/debs,readonly",
        "--mount", f"type=bind,src={dst.resolve()},dst=/staging",
        "--tmpfs", "/tmp:rw,nosuid,nodev,size=256m", IMAGE, "/bin/bash", "-ec", """
cd /staging
for d in bin sbin lib lib64; do mkdir -p usr/$d; ln -s usr/$d $d; done
for pkg; do dpkg-deb -x "/debs/$pkg" .; done
cd usr/bin
for link in sh:dash cc:gcc c++:g++ awk:gawk python3:python3.12; do
  name=${link%:*}
  if ! test -L "$name" && ! test -e "$name"; then ln -s "${link#*:}" "$name"; fi
done
""", "unpack", *names], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tarball", type=Path)
    parser.add_argument("packages", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("cpu", type=int)
    parser.add_argument("--fetch-packages", action="store_true",
                        help="download missing pinned Ubuntu packages outside the build")
    args = parser.parse_args()
    args.directory.mkdir(mode=0o700)
    unpack_source(args.tarball, args.directory/"source")
    toolchain(args.packages, args.directory/"tools", args.cpu, args.fetch_packages)
