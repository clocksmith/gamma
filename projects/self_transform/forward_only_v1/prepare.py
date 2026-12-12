"""Reconstruct the old base once, outside the forward-only experiment."""

import os

for key in [
    "VECLIB_MAXIMUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "OMP_NUM_THREADS",
    "MKL_NUM_THREADS",
]:
    os.environ[key] = "1"
import io, sys, zipfile, json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lattice_subspace_v1"))
import lattice_subspace_mve as old
import numpy as np


def main(path):
    print(
        "[run-contract] run_name=old_checkpoint_reconstruction pairs_input_spec=prior_study resume_from=none resume_stage=none decode=greedy eval_dataset_paths=HAR/train device=cpu schedule=A_then_B runtime_mode=cpu"
    )
    data = Path(path).read_bytes()
    report = Path(old.__file__).parent / "first"
    assert old.sha(data) == json.loads((report / "run.json").read_text())["har_sha256"]
    with (
        zipfile.ZipFile(io.BytesIO(data)) as outer,
        zipfile.ZipFile(io.BytesIO(outer.read("UCI HAR Dataset.zip"))) as z,
    ):
        raw, y, s = old.data(z)
    subset = np.isin(s, np.unique(s)[:5])
    q, sc = old.rowgrid(old.fit_mlp(old.features(raw[subset]), y[subset]))
    saved = b"".join(v.tobytes() for v in q + sc)
    assert old.sha(saved) == json.loads((report / "gate2.json").read_text())["q_hash"]
    with open("base.q16", "xb") as f:
        f.write(saved)
    print(len(saved), old.sha(saved))


if __name__ == "__main__":
    main(sys.argv[1])
