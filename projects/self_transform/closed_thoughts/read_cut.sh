#!/bin/bash
# Starts read_cut.py on Jupiter's processor, under a memory limit and never beside other work on Inkling. Set MODEL to the checkpoint folder.
# usage: read_cut.sh count REQUESTS.jsonl STORED THOUGHTS.jsonl        checks every stored file and counts the tokens, without the model, and prints here
#        read_cut.sh read NAME REQUESTS.jsonl STORED THOUGHTS.jsonl    the replay: NAME.json, once
# Its folder has to hold every file that CLOSED-PINS.sha256 names, and that list. They are the reader's files of ../house_rules/G1-PINS.sha256,
# ../brief/brief.py, ../lora_function/swift/more/simple.py, and read_cut.py and this script from here. The three inputs may lie anywhere.
# `read` comes back at once. NAME.log shows how far it is, and NAME.status holds the exit code when it ends: 0 done, 9 a pin differs, 124 over 90 minutes.
# It refuses to start, with code 8 and no status file, if NAME's files exist, beside another reader of ours, or with under 66 GB available.
# While it runs it stops itself when under 30 GB is available. LIMIT is the most memory it may take, in GB, 40 unless given.
set -uo pipefail
umask 077
: "${MODEL:?}"
cd "$(dirname "$0")" || exit 1
usage() { sed -n '3,4p' "$0"; exit 2; }
export CUDA_VISIBLE_DEVICES= ROCR_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES= VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null TOKENIZERS_PARALLELISM=false
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
pins() { sha256sum --quiet -c CLOSED-PINS.sha256; }
case ${1:-} in
count) test $# = 4 || usage; pins || exit 9; exec python3 -B read_cut.py none.json "$2" "$3" "$4" --count;;
read) test $# = 5 || usage; name=$2; case $name in *[!a-z0-9-]*|'') echo "NAME takes a to z, 0 to 9 and -"; exit 2;; esac;;
*) usage;;
esac
available() { awk '/MemAvailable/ {print int($2 * 1024 / 1000000)}' "${MEMINFO:-/proc/meminfo}"; }  # in MB
refused() {
    for f in "$name.json" "$name.log" "$name.status"; do test ! -e "$f" || { echo "$f exists"; return 0; }; done
    if pgrep -u "$(id -u)" -f '^[^ ]*python[0-9.]* .*(train|quick|record|think|passes|g1_read|change|run|more|brief|read_cut)[.]py( |$)' > /dev/null; then echo "a training or another reader is running"; return 0; fi
    test "$(available)" -ge 66000 || { echo "under 66 GB available: $(available) MB"; return 0; }
    return 1
}
if test -z "${INSIDE:-}"; then
    if refused; then exit 8; fi
    pins || exit 9
    for f in "$3" "$4/receipt.json" "$5"; do test -f "$f" || { echo "no $f"; exit 2; }; done
    exec systemd-run --user --collect --unit="tri1-closed-$name" -p MemoryMax="${LIMIT:-40}G" -p MemorySwapMax=0 -p OOMPolicy=continue --setenv=INSIDE=1 --setenv=MODEL="$MODEL" --setenv=PATH="$PATH" \
        --working-directory="$PWD" bash "$PWD/read_cut.sh" read "$name" "$(realpath "$3")" "$(realpath "$4")" "$(realpath "$5")"
fi
if why=$(refused); then echo "$why" >> "$name.refused"; exit 8; fi
job= rc=0 least=999999999
finish() { echo "least memory available: $((least / 1000)) GB" >> "$name.log"; echo "$1" > "$name.status"; exit "$1"; }
trap 'test -z "$job" || kill "$job" 2> /dev/null; finish 143' TERM INT
pins > "$name.log" 2>&1 || finish 9
echo "[run-contract] run_name=tri1-closed-$name pairs_input_spec=$3 resume_from=none resume_stage=none decode=greedy eval_dataset_paths=none device=cpu schedule=one_replay runtime_mode=cpu sweep_mode=after_train" >> "$name.log"
nice -n 12 timeout 90m python3 -Bu read_cut.py "$name.json" "$3" "$4" "$5" >> "$name.log" 2>&1 &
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
