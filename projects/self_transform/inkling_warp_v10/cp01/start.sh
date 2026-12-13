set -euo pipefail
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES=''
export OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
echo "[run-contract] run_name=cp01-enroll pairs_input_spec=cp01/data.json resume_from=none resume_stage=none decode=binary eval_dataset_paths=cp01/data.json:val device=cpu schedule=mixed_from_start runtime_mode=packed-cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
sha256sum -c MAPPED.sha256
(cd cp01 && sha256sum -c LOCK.sha256)
python3 -B build.py
python3 -B map.py
test ! -e cp01/scores.jsonl
test ! -e cp01/trace.jsonl
nice -n 10 timeout 45m python3 -B -m cp01.screen > cp01/trace.jsonl
