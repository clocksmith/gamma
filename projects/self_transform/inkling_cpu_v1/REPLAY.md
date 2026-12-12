# Replaying the Inkling CPU study

## Receipt only

From this directory run the following checks. The first four checks need only a hash tool and Python 3. The final synthetic checks also require PyTorch.

```sh
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c FEATURES.sha256
shasum -a 256 -c FREEZE.sha256
python3 -B audit.py
python3 -B -m unittest judge.test_score test_screen
```

The offline audit regrades the decisions, verifies the four-way balance and split identifiers, checks the chosen packet structure and links the endpoints to the saved hashes. Checking intermediate values from weights requires the model replay.

## From provisioned weights

Use Linux x86-64, Python with CPU PyTorch and tokenizers, GCC with OpenMP, Node 22, and at least 60 GiB of available RAM. The pinned Doppler text conversion and tokenizer must already be present. No checkpoint files, hidden states or dense weight rows are in Git. Set `MODEL` to the directory containing manifest.json. Set `BLAKE` to the absolute path of the Doppler src/storage/blake3.js implementation, whose digest is in the verification receipt. This experiment derived a separate CPU implementation from the local [Doppler runtime](https://github.com/clocksmith/doppler/tree/7dffc424bd9f5bf8fdf866667edcee8a3845c8d2/src/inference/pipelines/text/loop).

Use a fresh working directory. The scripts limit expert execution to six CPU threads and force the model tensors onto the CPU. Dense fitting uses one thread. The packed C kernels are for this exact verified manifest and model geometry. No long context, decoding cache or batching support is claimed.

```sh
set -eu
here="$PWD"
work=$(mktemp -d)
cp -R *.py *.mjs *.c *.sh *.sha256 PROTOCOL.md blind judge "$work/"
cd "$work"
sha256sum -c FEATURES.sha256
sha256sum -c FREEZE.sha256
node check.mjs "$MODEL" "$BLAKE" >verified.json
./launch.sh smoke.py "$MODEL" >smoke.log
./launch.sh extract.py "$MODEL" dev >dev.log
./launch.sh screen.py validation >selection.log
cmp validation/rows.json "$here/receipt/validation/rows.json"
cmp validation/score.json "$here/receipt/validation/score.json"
if python3 -B -c 'import json,sys;sys.exit(0 if json.load(open("validation/score.json"))["adapter_pass"] else 1)'; then
  (cd blind && sha256sum -c SHA256SUMS)
  ./launch.sh extract.py "$MODEL" test
  ./launch.sh screen.py test
  cmp test/rows.json "$here/receipt/test/rows.json"
  cmp test/score.json "$here/receipt/test/score.json"
fi
```

The study used a separate holdout author and a separate scorer. The author froze the test on the Mac. Jupiter received the split checksum without test cases during development. There is filesystem separation between hosts and shared local repository access between roles. Test access requires both validation controls. Any reproduction on the already published splits is a replay. CPU timing, serialization hashes and floating-point results may vary between hosts.
