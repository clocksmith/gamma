# Repeating the public LoRA comparison

Use **bash verify.sh** to verify the archived files, repeat the five small scoring and extraction tests and reconstruct the tables and qualification from every per-position score, public factor pin and registered outcome. This needs standard Python, Bash and shasum. The scorer is independent of PyTorch and the model. It cannot authenticate the source or model from the scores alone.

A new run requires the [six-thread CPU environment](../../inkling_warp_v11/duel/REPLAY.md), the same 282-shard Inkling 2 Mini revision, internet access for the pinned configurations and factor bytes and the original corpus files. The source files are [HumanEval](https://raw.githubusercontent.com/openai/human-eval/b9453e8f1865df0a0057a1383767caa400acfbcf/data/HumanEval.jsonl.gz) as he.gz and the [pinned QuixBugs archive](https://codeload.github.com/jkoppel/QuixBugs/zip/4257f44b0ff1181dedaedee6a447e133219fcebf) as qb.zip. Both are used as data with their SHA-256 pins in [the extractor](corpus.py). The collector executes neither input examples nor outputs. STUDY is the absolute path to projects/self_transform, DATA holds the two files, and MODEL holds the checkpoint and tokenizer. Use a new, empty scratch directory.

~~~sh
src="$STUDY/inkling_warp_v12/teachers"
bash "$src/stage.sh"
bash teachers/start.sh --public-factors
python3 -B judge12.py observed . |cmp - verdict.json
~~~

Compare the final scores, changed decisions and costs. The two numerical variants for Hermes use the same adapter file. Each product sees every requested site and all recurrent uses. The same CPU loads the original checkpoint once and compares all three releases. The output contains no weights or candidate code. The session log and full data inputs remain outside the receipt. Clock times and transfer details vary between runs. An exact return test applies within a session.
