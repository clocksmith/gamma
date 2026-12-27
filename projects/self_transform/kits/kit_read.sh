#!/bin/bash
# Starts kit_read.py on Jupiter's processor, under a memory limit and never beside other work on Inkling. Set MODEL to the checkpoint folder.
# usage: kit_read.sh count QUESTIONS.jsonl        counts the tokens, without the model, and prints here
#        kit_read.sh read NAME QUESTIONS.jsonl    the run: the folder NAME, once
# Its folder has to hold every file that KIT-PINS.sha256 names, and that list. They are the reader's files, as ../weak_spots/MADE.sha256 names them, and
# kit_read.py and this script from here. It is ../closed_thoughts/read_cut.sh with other names and limits.
# `read` comes back at once. NAME.log shows how far it is, and NAME.status holds the exit code when it ends: 0 done, 9 a pin differs, 124 over 60 minutes.
# It refuses to start, with code 8 and no status file, if NAME's files exist, beside another reader of ours, or with under 80 GB available.
# While it runs it stops itself when under 30 GB is available. LIMIT is the most memory it may take, in GB, 50 unless given.
set -uo pipefail
umask 077
: "${MODEL:?}"
cd "$(dirname "$0")" || exit 1
usage() { sed -n '3,4p' "$0"; exit 2; }
export CUDA_VISIBLE_DEVICES= ROCR_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES= VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null TOKENIZERS_PARALLELISM=false
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
pins() { sha256sum --quiet -c KIT-PINS.sha256; }
case ${1:-} in
count) test $# = 2 || usage; pins || exit 9; exec python3 -B kit_read.py none "$2" --count;;
read) test $# = 3 || usage; name=$2; case $name in *[!a-z0-9-]*|'') echo "NAME takes a to z, 0 to 9 and -"; exit 2;; esac;;
*) usage;;
esac
available() { awk '/MemAvailable/ {print int($2 * 1024 / 1000000)}' "${MEMINFO:-/proc/meminfo}"; }  # in MB
refused() {
    for f in "$name" "$name.log" "$name.status"; do test ! -e "$f" || { echo "$f exists"; return 0; }; done
    if pgrep -u "$(id -u)" -f '^[^ ]*python[0-9.]* .*(train|quick|record|think|passes|g1_read|change|run|more|brief|read_cut|kit_read|weak)[.]py( |$)' > /dev/null; then echo "a training or another reader is running"; return 0; fi
    test "$(available)" -ge 80000 || { echo "under 80 GB available: $(available) MB"; return 0; }
    return 1
}
if test -z "${INSIDE:-}"; then
    if refused; then exit 8; fi
    pins || exit 9
    test -f "$3" || { echo "no $3"; exit 2; }
    exec systemd-run --user --collect --unit="tri1-kits-$name" -p MemoryMax="${LIMIT:-50}G" -p MemorySwapMax=0 -p OOMPolicy=continue --setenv=INSIDE=1 --setenv=MODEL="$MODEL" --setenv=PATH="$PATH" \
        --working-directory="$PWD" bash "$PWD/kit_read.sh" read "$name" "$(realpath "$3")"
fi
if why=$(refused); then echo "$why" >> "$name.refused"; exit 8; fi
job= rc=0 least=999999999
finish() { echo "least memory available: $((least / 1000)) GB" >> "$name.log"; echo "$1" > "$name.status"; exit "$1"; }
trap 'test -z "$job" || kill "$job" 2> /dev/null; finish 143' TERM INT
pins > "$name.log" 2>&1 || finish 9
echo "[run-contract] run_name=tri1-kits-$name pairs_input_spec=$3 resume_from=none resume_stage=none decode=greedy eval_dataset_paths=none device=cpu schedule=one_arm runtime_mode=cpu sweep_mode=after_train" >> "$name.log"
nice -n 12 timeout 60m python3 -Bu kit_read.py "$name" "$3" >> "$name.log" 2>&1 &
job=$!
while kill -0 "$job" 2> /dev/null; do
    now=$(available)
    test "$now" -ge "$least" || least=$now
    test "$now" -gt 30000 || { echo "stopped: under 30 GB available" >> "$name.log"; kill "$job"; }
    sleep "${TICK:-1}"
done
wait "$job" || rc=$?
job=
finish "$rc"
