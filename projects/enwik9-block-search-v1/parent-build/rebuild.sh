#!/bin/bash
# Run the publisher's unmodified build inside a disposable offline Ubuntu builder.
# The caller provides pinned toolchain files and reviewed, profile-only sources.
set -eu
if [[ $# != 3 || ! "$3" =~ ^[0-9]+$ ]]; then
    echo 'usage: bash rebuild.sh SOURCE TOOLCHAIN_USR LEASED_CPU' >&2
    exit 2
fi
source_root=$(realpath "$1")
compiler_root=$(realpath "$2")
here=$(cd "$(dirname "$0")" && pwd)
image=sha256:ef91e4b15da8323a1523adb2b371998dcd3063dae8553cc2744c178ccc065bc4
[[ $(id -u) != 0 && -f "$source_root/build.sh" && -x "$compiler_root/bin/clang++-18" ]]
[[ ! -e "$source_root/prof_input/input" && ! -e "$source_root/training/tf/tree_upstream/prof_input/input" ]]
umask 077
out=$(mktemp -d ./parent.XXXXXXXX)
echo "Private build directory $out" >&2
docker run --pull never --rm --network none --read-only --cap-drop ALL \
    --security-opt no-new-privileges --user "$(id -u):$(id -g)" --cpuset-cpus "$3" \
    --pids-limit 192 --memory 5g --memory-swap 5g --log-driver none \
    --mount type=bind,src="$compiler_root",dst=/usr,readonly \
    --mount type=bind,src="$source_root",dst=/src,readonly \
    --tmpfs /tmp:rw,nosuid,nodev,size=512m \
    --tmpfs /work:rw,exec,nosuid,nodev,size=4g,mode=1777 --workdir /work \
    --env HOME=/work --env LC_ALL=C --env TZ=UTC "$image" /bin/bash -ec '
    trap "cat /sys/fs/cgroup/memory.peak >&2" EXIT
    test "$(wc -l < /proc/net/route)" -eq 1
    test "$(cat /sys/fs/cgroup/memory.swap.max)" = 0
    echo "cf248b4aca0a99de6c6b4f1b0918ca802e3dc3b8678c1ec2d17377b38e15bb6d  /src/pgo_data/default.profdata" | sha256sum -c - >&2
    test ! -e /work/enwik9
    umask 022
    /bin/bash /src/build.sh >&2
    sha256sum ./comp9 >&2
    cat ./comp9' >"$out/comp9" 2>"$out/build.log"
python3 -B "$here/verify.py" "$out/comp9" "$source_root"
