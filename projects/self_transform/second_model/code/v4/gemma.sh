#!/bin/bash
# One run of gemma.py on Orin. usage: gemma.sh practice|full. PAUSE is the seconds between two questions, 0 unless given.
# It checks the pins first. NAME.log says what happened, NAME.status holds the exit code: 0 done, 9 a pin differs, the others as in gemma.py.
# 11 means that somebody else uses the model, so it stayed loaded. If gemma.py was killed and could not unload the model, this does it, but not then.
set -uo pipefail
umask 077
case ${1:-} in practice|full) name=$1;; *) echo "usage: gemma.sh practice|full"; exit 2;; esac
export PYTHONDONTWRITEBYTECODE=1 XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
cd "$(dirname "$0")" || exit 1
for f in "$name" "$name.log" "$name.status"; do test ! -e "$f" || { echo "$f exists"; exit 1; }; done
finish() { echo "$1" > "$name.status"; exit "$1"; }
for f in gemma.sh gemma.py "$name-requests.jsonl" "$name-examples.jsonl"; do
    line=$(grep "  $f\$" PINS.sha256) && sha256sum --quiet -c - <<< "$line" >> "$name.log" 2>&1 || { echo "$f is not the pinned file" >> "$name.log"; finish 9; }
done
trap : TERM  # systemd tells every process here to stop. gemma.py listens for that itself, and this waits for it
python3 -Bu gemma.py "$name" --pause "${PAUSE:-0}" >> "$name.log" 2>&1
rc=$?
if test -e "$name/loaded"; then
    echo "gemma.py ended with $rc and has not unloaded the model" >> "$name.log"
    python3 -B gemma.py "$name" --unload >> "$name.log" 2>&1
    test $? != 11 || rc=11
fi
finish "$rc"
