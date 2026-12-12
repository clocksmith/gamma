"""Frozen prefix features, never read test inputs before the validation lock."""

import sys, json, hashlib, time, random
from pathlib import Path
from tokenizers import Tokenizer
import torch as t
from cpu import Model, PIN


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def split(name):
    if name == "test":
        assert (
            sha("blind/cases.json")
            == "cdc6e8f4a3a8756ccee5812f1362e9dc7661455409d1e0a53b99efc4b216746c"
        )
        return json.loads(Path("blind/cases.json").read_text())
    rng = random.Random(202612120 if name == "train" else 202612121)
    digits = range(4) if name == "train" else (4, 5)
    nums = []
    for even in (False, True):
        for low in (False, True):
            pool = [
                n
                for n in range(100, 900)
                if n // 10 % 10 in digits and (n % 2 == 0) == even and (n < 500) == low
            ]
            nums += rng.sample(pool, 16 if name == "train" else 6)
    rng.shuffle(nums)
    return nums


def main(model_dir, stage):
    if stage == "test":
        from screen import qualified

        qualified()
    else:
        assert stage == "dev"
    print(
        "[run-contract] run_name=inkling_features pairs_input_spec=PROTOCOL.md resume_from=none resume_stage=none decode=greedy eval_dataset_paths="
        + stage
        + " device=cpu schedule=A_then_B runtime_mode=cpu"
    )
    print(PIN, t.__version__, t.get_num_threads())
    assert (
        sha(model_dir / "tokenizer.json")
        == "b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04"
    )
    tok = Tokenizer.from_file(str(model_dir / "tokenizer.json"))

    def encode(s):
        return tok.encode(s, add_special_tokens=False).ids

    assert encode(" Yes") == [155156] and encode(" No") == [150166]
    model = Model(model_dir)
    rows = model.d["lm_head.weight"][[155156, 150166]].clone()
    assert rows.dtype == t.bfloat16
    print("loaded", len(model.d))
    for name in ["train", "validation"] if stage == "dev" else ["test"]:
        X = []
        keys = []
        start = time.monotonic()
        for i, n in enumerate(split(name)):
            for task, text in [("even", f"{n} even?"), ("below", f"{n}<500?")]:
                ids = encode(text)
                h = model.hidden(ids)[-1].clone()
                X.append(h)
                keys.append((task, n, ids))
            if i % 4 == 3:
                print(name, i + 1, round(time.monotonic() - start, 3))
        with open(name + ".pt", "xb") as f:
            t.save((keys, t.stack(X), rows), f)
        print(name, "done", sha(name + ".pt"))


if __name__ == "__main__":
    if not __debug__:
        raise ValueError()
    main(Path(sys.argv[1]), sys.argv[2])
