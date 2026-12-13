set -euo pipefail
echo "[run-contract] run_name=iw11-shape pairs_input_spec=data.json:val resume_from=none resume_stage=none decode=binary eval_dataset_paths=data.json:val device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
shasum -a 256 -c geometry/lock.sha256
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -B -c 'import subprocess;subprocess.run(["python3","-B","geometry/find.py"],stdout=open("geometry/proofs.json","x"),check=True,timeout=120)'
python3 -B geometry/check.py >geometry/results.json
