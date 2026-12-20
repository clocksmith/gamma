# WGSL logic repairs

Training pairs for repairing the logic of WGSL helpers. [bank.mjs](bank.mjs) holds 161 correct helpers, each with a JavaScript reference and 2 to 4 hand-written broken versions. [fit.jsonl](fit.jsonl) holds the 503 resulting rows.

A separate Claude agent wrote it and has not seen the sealed test set or results on it.

| Rows | Count | Share |
| --- | ---: | ---: |
| Compile and give wrong values | 494 | 98% |
| Need two or more changed lines | 319 | 63% |
| Do not compile | 9 | 2% |

Rebuild on a Mac with Doppler's `webgpu` package:

```
node build.mjs fit.jsonl
```

The build runs each helper on at least 128 inputs. It stops if a reference disagrees or a broken version is never wrong.

## Limits

- Changed lines are counted toward the given answer, without edits that make no difference. Another correct answer may be closer.
- Some references follow the same formula as the WGSL.
- A few helpers are close relatives of old tasks, such as `sub_sat_i` and `add_sat`.
- The longest row is 510 of 512 tokens. Only `train.py` checks this.
- Some helpers resemble sealed tasks, because two similar models thought of the same ones. Do not train on `fit.jsonl` as it is. [overlap.py](../sealed/overlap.py) writes the version to train on.
