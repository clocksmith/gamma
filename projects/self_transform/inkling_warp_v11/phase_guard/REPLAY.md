# Replay the retention control

Run **bash verify.sh** in this directory with Python 3.10 or newer, NumPy and shasum. It checks all published files, source pins, small interpolation problems and the [independent decision reader](guard_judge.py). That reader starts with every scalar margin, checks the measured references against [the uncorrected query run](../query/runs), binds all factor files and all final digests, and recalculates the decision and transfer criteria. It does not recompute the model. Set WITH_TENSORS=1 with CPU PyTorch installed to exercise independent integer arithmetic and a generated suffix block too. These generated inputs test compatibility only.

For the measured experiment first complete [the five query groups](../query/REPLAY.md) on the original host. Use their completed directory named iw11-query in the parent of the fresh run directory. Keep their primary verdict alongside the raw outcomes. Export STUDY as the absolute path to projects/self_transform and MODEL as that study's original Inkling 2 Mini checkpoint. Use the same CPU software, 6 CPU threads, 55 GiB free on entry and the original memory guard. No GPU. Under Linux in an empty directory run

~~~sh
src="$STUDY/inkling_warp_v11/phase_guard"
bash "$src/stage.sh"
bash guard/start.sh
python3 -B guard_judge.py observed ../iw11-query manifest.json retain.json guard/additional.json | cmp - observed/verdict.json
cmp observed/locked.json "$src/observed/locked.json"
~~~

Check margin tolerances, decisions and field hashes separately from timing. Round trips cover the deployed integer grid and its FP32 view. They do not reverse the initial BF16 conversion. The reader sees the registered group roster. The protection routine accepts only the fitted A factor and two matrices of seven query inputs per prompt. The B factor is left unchanged. It sees no task labels, factual answers or development inputs. Stored margins from the full fit and identity runs enter the independent comparison only.

The additional list is public development data prepared before model use. The same author wrote and scored it. Neither these questions nor the repeated five fits are independent confirmation tasks. All post-correction scores are obtained in the final block with a replay against the complete checkpoint on all 32 further probes. Each policy, fitting and protection panel includes a recorded comparison against a full base pass. Earlier uninterrupted passes at the other original endpoints are compared from the public archive. Attribute automatic routing to no arm. Bypass assumes an application with access to the explicit task identifier.
