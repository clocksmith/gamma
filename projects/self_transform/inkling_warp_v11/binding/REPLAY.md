# Verification

Run `bash verify.sh` inside this directory for the hashes, expansion, per-case checks, guard checks and independent scoring. Add `WITH_TENSORS=1` for the two lexical controls, which require NumPy. The parent [replay notes](../REPLAY.md) describe the six-thread Linux CPU setup. In a new empty scratch directory with STUDY and MODEL set, use

```sh
bash "$STUDY/inkling_warp_v11/binding/replay.sh"
mkdir focus
cp "$STUDY"/inkling_warp_v11/binding/focus/{*.py,*.sh,PLAN.md,input.jsonl,lock.sha256} focus/
bash focus/start.sh
python3 -B -m focus.verify >focus/results.json
```

The enrollment trial uses the parent's independent score.py. The follow-up rewrite check reuses its threshold and pair metrics and verifies the hashes of the two deployed sites against the screen. Its embedding in the scratch layout is flat. Raw margins, time and memory may differ across hosts. No GPU or unseen query is required for either run.
