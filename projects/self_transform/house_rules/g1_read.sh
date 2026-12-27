#!/bin/bash
# Starts g1_read.py on Jupiter's processor, under a memory limit and never beside other work on Inkling. Set MODEL to the checkpoint folder.
# usage: g1_read.sh practice                 writes four made-up thoughts and answers, then reads them: made/ and practice.json
#        g1_read.sh read REQUESTS.jsonl ARM  reads one arm's finished answers: scores.json
#        g1_read.sh count REQUESTS.jsonl ARM only counts the tokens, without the model, and prints them here
# It comes back at once. NAME.log shows how far it is, and NAME.status holds the exit code when it ends: 0 done, 9 a pin differs, 124 over 90 minutes.
# It refuses to start, with code 8 and no status file, beside a training or another reader of ours, or with under 66 GB available. cpu.py wants 64.5.
# While it runs it stops itself when under 30 GB is available. LIMIT is the most memory it may take, in GB, 40 unless given.
set -uo pipefail
umask 077
: "${MODEL:?}"
cd "$(dirname "$0")" || exit 1
case ${1:-} in
practice) name=practice files=(practice.json made);;
read) test $# = 3 || { echo "read needs REQUESTS and ARM"; exit 2; }; name=scores files=(scores.json);;
count) test $# = 3 || { echo "count needs REQUESTS and ARM"; exit 2; }; name=;;
*) sed -n '3,5p' "$0"; exit 2;;
esac
export CUDA_VISIBLE_DEVICES= ROCR_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES= VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null TOKENIZERS_PARALLELISM=false
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
pins() { sha256sum --quiet -c G1-PINS.sha256; }
if test -z "$name"; then pins && exec python3 -B g1_read.py read none.json "$2" "$3" --count; exit 9; fi
available() { awk '/MemAvailable/ {print int($2 * 1024 / 1000000)}' "${MEMINFO:-/proc/meminfo}"; }  # in MB
refused() {
    for f in "${files[@]}" "$name.log" "$name.status"; do test ! -e "$f" || { echo "$f exists"; return 0; }; done
    if pgrep -u "$(id -u)" -f '^[^ ]*python[0-9.]* .*(train|quick|record|think|passes|g1_read)[.]py( |$)' > /dev/null; then echo "a training or another reader is running"; return 0; fi
    test "$(available)" -ge 66000 || { echo "under 66 GB available: $(available) MB"; return 0; }
    return 1
}
if test -z "${INSIDE:-}"; then
    if refused; then exit 8; fi
    pins || exit 9
    args=("$1"); test "$1" = practice || args+=("$(realpath "$2")" "$(realpath "$3")")
    exec systemd-run --user --collect --unit="tri1-g1-$name" -p MemoryMax="${LIMIT:-40}G" -p MemorySwapMax=0 -p OOMPolicy=continue --setenv=INSIDE=1 --setenv=MODEL="$MODEL" --setenv=PATH="$PATH" \
        --working-directory="$PWD" bash "$PWD/g1_read.sh" "${args[@]}"
fi
if why=$(refused); then echo "$why" >> "$name.refused"; exit 8; fi
job= rc=0 least=999999999
finish() { echo "least memory available: $((least / 1000)) GB" >> "$name.log"; echo "$1" > "$name.status"; exit "$1"; }
trap 'test -z "$job" || kill "$job" 2> /dev/null; finish 143' TERM INT
pins > "$name.log" 2>&1 || finish 9
echo "[run-contract] run_name=tri1-g1-$name pairs_input_spec=$([ "$name" = scores ] && echo "$2" || echo practice-requests.jsonl) resume_from=none resume_stage=none decode=greedy eval_dataset_paths=none device=cpu schedule=one_arm runtime_mode=cpu sweep_mode=after_train" >> "$name.log"
run() {
    nice -n 12 timeout 90m python3 -Bu g1_read.py "$@" >> "$name.log" 2>&1 &
    job=$!
    while kill -0 "$job" 2> /dev/null; do
        now=$(available)
        test "$now" -ge "$least" || least=$now
        test "$now" -gt 30000 || { echo "stopped: under 30 GB available" >> "$name.log"; kill "$job"; }
        sleep "${TICK:-1}"
    done
    wait "$job" || rc=$?
    job=
}
if test "$name" = practice; then
    run write made practice-requests.jsonl --level low --window 3150 --answer 60
    test "$rc" != 0 || run read practice.json practice-requests.jsonl made
else
    run read scores.json "$2" "$3"
fi
finish "$rc"
