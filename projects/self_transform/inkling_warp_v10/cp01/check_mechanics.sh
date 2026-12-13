set -eu
shasum -a 256 -c MECHANICS.sha256
echo "[run-contract] run_name=cp01-unit pairs_input_spec=synthetic resume_from=none resume_stage=none decode=binary eval_dataset_paths=synthetic device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train" >&2
python3 -B -c 'import subprocess; subprocess.run(["python3","-B","cp01/mechanics.py"],check=True,timeout=60)'
