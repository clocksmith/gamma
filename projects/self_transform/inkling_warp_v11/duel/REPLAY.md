# Two recurrent rank-four controls and a separate integer comparison

## Inputs

The [training procedure](PLAN.md) operates only on the public development files. [prepare_inputs.py](prepare_inputs.py) asks the original scorer to identify the qualifying tasks in the two failed panels and checks all new materialized inputs against the committed manifest. The task keys, fitted margins at the two endpoints, and the independent [decision scorer](score_duel.py) allow a separate count of correct answers, ordered pairs and pairs where both answers are correct. An answer needs a strictly positive score to be YES.

All runs use the same unmodified checkpoint shards. The host is Jupiter, an AMD Ryzen AI Max+ 395 CPU with Linux x86-64, GCC 15.2.0, Python 3.14.4, torch 2.11.0, NumPy 2.4.4 and tokenizers 0.22.2. GPU paths are disabled. Run one experiment at a time with six CPU threads, at least 55 GiB available when each process starts and the memory guard enabled. Strict parity checks can reject a different math library or host. Do not suppress these checks.

## Run the controls

Start in a separate empty working directory, with paths set to your local sources and verified Inkling checkpoint. The commands do not require the blind items.

```sh
export STUDY=/path/to/gamma/projects/self_transform
export MODEL=/path/to/inkling-2-mini-text-bf16-af32
src="$STUDY/inkling_warp_v11"
mkdir controls
cd controls
bash "$src/duel/stage.sh"
bash start.sh
cmp fits.jsonl "$src/duel/fits.jsonl"
cmp results.jsonl "$src/duel/results.jsonl"
export CONTROL="$PWD"
```

The cached prefix covers layers 0 to 16 and the first layer 17 through the input of its output projection. The model recomputes all downstream activations on every update and reads the same edited weights on later passes. The first saved fitting row labeled step 0 is the common unedited score for computing the prior correction. The initial post-SVD loss comes from the first actual update trace. The step 25 rows are new forwards through each terminal setting. Each file of adapter factors stores first layer 17, then 23. Each layer has float32 input weights (4 by 3072) followed by output weights (2304 by 4) in row-major little-endian order.

## Run the integer alternatives

With the same absolute paths, use a second empty directory next to controls. The [signed comparison](../signed/DESIGN.md) first verifies both LoRA fits and their predictions. It trains its own coefficients without reading these predictions or parameters. The signed-byte merge consumes a trained adapter separately.

```sh
cd ..
mkdir integer-run
cd integer-run
bash "$src/signed/stage.sh"
bash integer/reference.sh
bash integer/start.sh
cmp predictions.jsonl "$src/signed/predictions.jsonl"
cmp retention.jsonl "$src/signed/retention.jsonl"
```

Do not mix artifact sets across starts. Check the captured seeds, final factors and packet digests as well as scores. The hosts read full layers and experts from the checkpoint. Reading the small files in this tree alone cannot replay the forward passes.
