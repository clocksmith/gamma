#!/bin/bash
# Starts sql_read.py on Jupiter's processor, under a memory limit and never beside other work on Inkling. Set MODEL to the checkpoint folder.
# usage: sql_read.sh count once QUESTIONS.jsonl [TRAIN_SQL0.jsonl [OPENING]] counts real tokens without loading the model
#        sql_read.sh preflight once PREFLIGHT66.jsonl                       checks all 66 paired prompts before draw (no model load)
#        sql_read.sh read once NAME QUESTIONS.jsonl OPENING SECONDS_LEFT    runs once arm with fixed OPENING and remaining clock seconds
# Adapted from ../intents/intent_read.sh: keeps the same 21 reader pins (RETENTION-PINS.sha256), drops thought/states arms,
# requires fixed OPENING from preflight and explicit SECONDS_LEFT from the single 3,600 s clock (60 s reserved for marking),
# and adds sql_read.py to the mutual-exclusion check.
set -uo pipefail
umask 077
: "${MODEL:?}"
cd "$(dirname "$0")" || exit 1
usage() { sed -n '3,5p' "$0"; exit 2; }
export CUDA_VISIBLE_DEVICES= ROCR_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES= VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null TOKENIZERS_PARALLELISM=false
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
pins() { sha256sum --quiet -c RETENTION-PINS.sha256; }
case ${1:-} in
count)
    if test $# = 3; then
        pins || exit 9
        exec python3 -B sql_read.py "$2" none "$3" --count
    elif test $# = 4; then
        pins || exit 9
        exec python3 -B sql_read.py "$2" none "$3" --count --sql-lengths "$4"
    elif test $# = 5; then
        pins || exit 9
        exec python3 -B sql_read.py "$2" none "$3" --count --sql-lengths "$4" --opening "$5"
    else
        usage
    fi;;
preflight)
    test $# = 3 || usage
    pins || exit 9
    exec python3 -B sql_read.py "$2" none "$3" --count --preflight;;
read) test $# = 6 || usage; arm=$2 name=$3 opening=$5 seconds=$6
    case $arm in once) ;; *) usage;; esac
    case $name in *[!a-z0-9-]*|'') echo "NAME takes a to z, 0 to 9 and -"; exit 2;; esac
    case $opening in *[!0-9]*|''|0) echo "OPENING must be a positive integer"; exit 2;; esac
    case $seconds in *[!0-9]*|''|0) echo "SECONDS_LEFT must be a positive integer"; exit 2;; esac
    test "$seconds" -le 3600 || { echo "SECONDS_LEFT cannot exceed 3600"; exit 2; }
    most="${seconds}s";;
*) usage;;
esac
available() { awk '/MemAvailable/ {print int($2 * 1024 / 1000000)}' "${MEMINFO:-/proc/meminfo}"; }  # in MB
refused() {
    for f in "$name" "$name.log" "$name.status"; do test ! -e "$f" || { echo "$f exists"; return 0; }; done
    if pgrep -u "$(id -u)" -f '^[^ ]*python[0-9.]* .*(train|quick|record|think|passes|g1_read|change|run|more|brief|read_cut|kit_read|intent_read|sql_read|weak)[.]py( |$)' > /dev/null; then echo "a training or another reader is running"; return 0; fi
    test "$(available)" -ge 80000 || { echo "under 80 GB available: $(available) MB"; return 0; }
    return 1
}
if test -z "${INSIDE:-}"; then
    if refused; then exit 8; fi
    pins || exit 9
    test -f "$4" || { echo "no $4"; exit 2; }
    exec systemd-run --user --collect --unit="tri1-atis-ret-$name" -p MemoryMax="${LIMIT:-50}G" -p MemorySwapMax=0 -p OOMPolicy=continue --setenv=INSIDE=1 --setenv=MODEL="$MODEL" --setenv=PATH="$PATH" \
        --working-directory="$PWD" bash "$PWD/sql_read.sh" read "$arm" "$name" "$(realpath "$4")" "$opening" "$seconds"
fi
if why=$(refused); then echo "$why" >> "$name.refused"; exit 8; fi
job= rc=0 least=999999999
finish() { echo "least memory available: $((least / 1000)) GB" >> "$name.log"; echo "$1" > "$name.status"; exit "$1"; }
trap 'test -z "$job" || kill "$job" 2> /dev/null; finish 143' TERM INT
pins > "$name.log" 2>&1 || finish 9
echo "[run-contract] run_name=tri1-atis-ret-$name pairs_input_spec=$4 resume_from=none resume_stage=none decode=greedy eval_dataset_paths=none device=cpu schedule=$arm runtime_mode=cpu sweep_mode=after_train fixed_opening=$opening timeout_seconds=$seconds" >> "$name.log"
nice -n 12 timeout "$most" python3 -Bu sql_read.py "$arm" "$name" "$4" --opening "$opening" >> "$name.log" 2>&1 &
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
