# Replay in a fresh directory

Use Python 3 with NumPy 2.2.3 and SciPy 1.15.2, matching the measured run. The wrapper selects one BLAS thread where supported. The repository contains source, seeds, digests, scores and timings. It excludes raw datasets and individual movie predictions. No network access, model or accelerator is required for the receipt checks.

Run from the directory containing this file.

```sh
./replay.sh check
```

This replays the speed gate, includes checks on both endpoints and the alternative Woodbury path, tests 240 constructed streams, and exercises the independent scoring controls. It cannot validate the original clock readings or prove numerical bounds on arbitrary hardware.

## Full timing study

Supply the [UCI smartphone activity archive](https://archive.ics.uci.edu/static/public/240/human+activity+recognition+using+smartphones.zip) as `audit/har.zip`. Credit [Anguita et al., UCI HAR](https://archive.ics.uci.edu/dataset/240/human+activity+recognition+using+smartphones). Supply the original LeCun et al. MNIST uncompressed training images and labels. The sealed generator resolves the path from HOME. You can stage an isolated temporary HOME without changing the source.

```sh
root=$(mktemp -d)
raw="$root/deco-scratch/self-transform-external-transfer/data/MNIST/raw"
mkdir -p "$raw"
cp /path/to/train-images-idx3-ubyte /path/to/train-labels-idx1-ubyte "$raw/"
HOME="$root" ./replay.sh timing new-receipts
```

The generator checks every design matrix and response hash against the independent manifest. The timing script writes a new directory and refuses to reuse it. Timing is machine dependent. The original files are under audit/first.

## Ratings study

Obtain [MovieLens 100K from GroupLens](https://grouplens.org/datasets/movielens/100k/) for research under the accompanying terms. See [Harper and Konstan, 2015](https://doi.org/10.1145/2827872). Place ml-100k.zip here. For the original byte comparison use the pinned Python and BLAS stack.

```sh
./replay.sh ratings
```

The wrapper rebuilds the development TSV and test stream, checks the source closure, exercises leakage controls, recomputes predictions and compares scores and prediction hashes. A timing difference does not affect the score. The original timing receipt was copied as results/frozen.timing.json. Generated files stay local. The ratings test has a negative verdict. Successful replay means the results match.

## Rolling transfer

Supply the [UCI Bike Sharing dataset](https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip) as window/bike.zip. Credit [Hadi Fanaee-T, UCI Bike Sharing](https://doi.org/10.24432/C5W894).

```sh
./replay.sh rolling fresh-rolling
```

The independent judge exits 1 on a failed speed gate. That was the observed outcome on the original rolling test. The separate check command reproduces both positive and negative decisions without re-timing.

The calibration snapshot dev/study1.py.gz preserves the original file bytes, including whitespace. The ratings command unpacks it before checking its digest. This historical snapshot recorded development sweeps. The scored implementation is study.py.
