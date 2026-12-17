"""Build the referee panel on the host. No judge file is read or distributed."""
from pathlib import Path
import hashlib
import json
import sys

from tokenizers import Tokenizer

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "inkling_warp_v15"))
from desks import DESKS, TOKEN, key

DESKS_FILE = "115e656fc05a1a4bdc4c7fdf1ea4173b2a0fa6ef2e95ec32554cbd71ac6dff54"
END, MESSAGE, TXT, MODEL = 200010, 200000, 200004, 200001


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(x):
    return (json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n").encode()


def build(desks, tokenizer, practice=False):
    assert sha(desks.read_bytes()) == DESKS_FILE and sha(tokenizer.read_bytes()) == TOKEN
    data = json.loads(desks.read_bytes())
    tok = Tokenizer.from_file(str(tokenizer))
    def text(ids):
        return tok.decode(ids, skip_special_tokens=False)

    def tokens(s):
        ids = tok.encode(s, add_special_tokens=False).ids
        assert ids and text(ids) == s and not set(ids) & {91, 28, END}
        return ids

    assert set(data) == set(DESKS)
    names = sorted({f.split("=")[0] for item in data.values() for r in item["fit"]
                    for f in text(r["goal"][:-1]).split("|")[1:]})
    assert len(names) == 38 and text([91]) == "|" and text([28]) == "="
    roles = [tokens(s) for s in names]
    actions = {desk: [tokens(s) for s in spec.split()] for desk, spec in DESKS.items()}
    items = []
    for desk in sorted(data):
        pool = data[desk]["val" if practice else "dev"]["near"]
        selected = sorted(pool, key=lambda x: key(["referee-1017", x["case"]]))
        for row in selected[:1 if practice else len(pool)//2]:
            if not practice:
                assert set(row) == {"case", "ids"}
            ids = row["ids"]
            split = len(ids) - 1 - ids[::-1].index(MESSAGE)
            assert ids[split+1] == TXT and ids[-3:] == [END, MODEL, TXT]
            words = text(ids[split + 2:-3]).split()
            terms = [[i, j, tokens(" ".join(words[i:j]))] for i in range(len(words))
                     for j in range(i+1, len(words)+1)]
            assert len(ids)+48 < 1024 and terms
            for a in actions[desk]:
                for r, name in zip(roles, names):
                    before = ids + a + [91]
                    assert text(before + r + [28]) == text(before) + name + "="
            items.append({"case": row["case"], "desk": desk, "ids": ids, "terms": terms})
    items.sort(key=lambda q: key(["schedule-1017", q["case"]]))
    assert len({x["case"] for x in items}) == len(items) == (6 if practice else 64)
    return {"practice": practice, "items": items, "roles": roles, "actions": actions}


if __name__ == "__main__":
    data = build(Path(sys.argv[1]), Path(sys.argv[2]), "--practice" in sys.argv[4:])
    with Path(sys.argv[3]).open("xb") as f:
        f.write(canonical(data))
