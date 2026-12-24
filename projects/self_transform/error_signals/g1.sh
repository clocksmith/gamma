#!/bin/bash
# One run of G1's record.py on Jupiter's CPU, beside whatever else runs there. quick.sh is the model for it.
# usage: g1.sh practice|development|fresh. Set MODEL to the checkpoint folder. LANES is 12 unless given. Six lanes take about 5 GB less.
# It checks every pin first and again before the model starts, waits until its largest memory and 36 GB more are available, and stops itself when
# under 30 GB is available. cpu.py stops sooner, under 34.4 GB. NAME.status holds the exit code: 0 done, 9 a pin differs, 8 the sizes could not be counted. A stopped run is never graded.
set -uo pipefail
umask 077
: "${MODEL:?}"
case ${1:-} in practice|development|fresh) name=$1;; *) echo "usage: g1.sh practice|development|fresh"; exit 2;; esac
examples=examples.jsonl again=() lanes=${LANES:-12}
test "$name" != practice || { examples=practice-examples.jsonl; again=(--again); }
export CUDA_VISIBLE_DEVICES= ROCR_VISIBLE_DEVICES= HIP_VISIBLE_DEVICES= VK_DRIVER_FILES=/dev/null VK_ICD_FILENAMES=/dev/null
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=6 OMP_DYNAMIC=false
available() { awk '/MemAvailable/ {print int($2 * 1024 / 1000000)}' "${MEMINFO:-/proc/meminfo}"; }  # in MB
cd "$(dirname "$0")" || exit 1
for f in "$name" "$name.log" "$name.status"; do test ! -e "$f" || { echo "$f exists"; exit 1; }; done
pins() {
    for f in g1.sh record.py quick.py shared.py expert.so "$name-requests.jsonl" "$examples"; do grep -q "  $f\$" PINS.sha256 || { echo "$f is not pinned"; return 1; }; done
    sha256sum --quiet -c PINS.sha256
}
pins > "$name.log" 2>&1 || { echo 9 > "$name.status"; exit 1; }
options=("$name" "$name-requests.jsonl" "$examples" --answer 200 --lanes "$lanes" ${again[@]+"${again[@]}"})
sizes=$(python3 -B record.py "${options[@]}" --count 2>> "$name.log")
most=$(sed -n 's/.*largest memory in GB \([0-9]*\).*/\1/p' <<< "$sizes")
test -n "$most" || { echo "no sizes: $sizes" >> "$name.log"; echo 8 > "$name.status"; exit 1; }
need=$((most + 36))  # cpu.py stops while it reads if under 32 GiB is available, which is 34.4 GB
test "$need" -ge 66 || need=66  # and it does not load the model under 60 GiB, which is 64.5 GB
echo "waits for $need GB" >> "$name.log"
until test "$(available)" -gt $((need * 1000)); do sleep "${TICK:-20}"; done
pins >> "$name.log" 2>&1 || { echo 9 > "$name.status"; exit 1; }  # after the wait, so nothing can change during it
echo "[run-contract] run_name=$name pairs_input_spec=$name-requests.jsonl resume_from=none resume_stage=none decode=greedy eval_dataset_paths=$name-requests.jsonl device=cpu schedule=one_arm runtime_mode=cpu sweep_mode=after_train" >> "$name.log"
rc=0 least=999999999
nice -n 14 python3 -Bu record.py "${options[@]}" >> "$name.log" 2>&1 &
job=$!
while kill -0 "$job" 2>/dev/null; do
    now=$(available)
    test "$now" -ge "$least" || least=$now
    test "$now" -gt 30000 || { echo "stopped: under 30 GB available" >> "$name.log"; kill "$job"; }
    sleep 1
done
wait "$job" || rc=$?
echo "least memory available: $((least / 1000)) GB" >> "$name.log"
echo "$rc" > "$name.status"
exit "$rc"
