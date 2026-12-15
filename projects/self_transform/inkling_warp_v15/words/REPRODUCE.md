# English EWT word tagging splits

The source is the local Universal Dependencies English Web Treebank training file
`~/deco-scratch/iw12-service-stage/voice_sources/en_ewt-ud-train.conllu`.
The SHA256 of the unmodified bytes is
`fa6b2c9fc048273ee52f9609bcdc5880df366b6b72847e01a353259ea78c2a37`.
The original run used CPython 3.13.2 with Unicode 15.1.0 and the standard library.

Each item uses every FORM in sentence order. The key contains the corresponding
UPOS values, including punctuation. Documents follow the most recent
`# newdoc id`. Reject any sentence with a range or empty node and retain
11 through 20 integer rows. Count duplicates over the full source before
filtering. Reject every occurrence if either the source sentence text or
the space-joined integer FORMs occurs more than once in its respective
normalized collection. Normalization uses Unicode NFKC, case folding and
whitespace collapse. The supplied forms remain unchanged.

The author generated 32 random bytes with Python's secrets.token_bytes and
committed their SHA256 before selection. HMAC-SHA256 keyed by these bytes
ranks document IDs and zero-based source sentence ordinals. Different domain
strings separate each split, the document and sentence selections, and
opaque item IDs. Select 200 reserve, 64 validation and 80 development
documents in that order, drawing one sentence per document and removing
those documents from later draws. Draw 256 sentences without replacement
from the remaining documents for training. No tag influences sampling.
The generator checks disjointness, uniqueness, lengths and UPOS validity.

## Verification and reproduction

Keep the seed and reserve files private until release. The raw seed is
`private/seed.bin`. Its SHA256 commitment is in `seed-commitment.sha256`.
To verify the existing private copy, run the following from its directory.

```sh
umask 077
python3 -B make_words.py verify
```

After seed release, place unmodified copies of `make_words.py`,
`REPRODUCE.md` and `seed-commitment.sha256` in an otherwise empty
directory of mode 0700. In that directory, run the commands below with
the actual paths to the released binary seed and pinned source.

```sh
umask 077
chmod 600 make_words.py REPRODUCE.md seed-commitment.sha256
mkdir -m 700 private
install -m 600 /path/to/released-seed.bin private/seed.bin
python3 -B make_words.py build --source /path/to/en_ewt-ud-train.conllu
python3 -B make_words.py verify --source /path/to/en_ewt-ud-train.conllu
```

Compare the printed SHA256 of the generated `SHA256SUMS` file with the
independently recorded digest. Build refuses to overwrite existing outputs.
Verification recomputes the outputs in memory and checks for byte equality.
