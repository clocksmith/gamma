#!/usr/bin/env python3
"""Count the first step of the spanning lemma on a full instance without writing the proof.

For the rank part (S = block span, dimension r), the top-level derivation needs one bound for each
distinct hyperplane ker(w_e) of the r-dimensional coefficient space, i.e. one for each distinct
projective class of entry coordinate vectors w_e. Each of those is itself an (r-1)-dimensional
instance of the same lemma. This prints r, the entry count and that first-level family size.

    python3 -B top_family.py A08_JSON A08_TREE_JSON [--no-cap]
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sixbit_veripb as T  # noqa: E402


def main():
    corpus = json.loads(Path(sys.argv[1]).read_text())["corpora"]["A08"]["programs"]
    tree = json.loads(Path(sys.argv[2]).read_text())
    cap = 10**9 if "--no-cap" in sys.argv else T.W2.MAX_BYTES_W2
    p = tree["prime"]
    m = T.Model(corpus, p, tree["base"], cap)
    R, piv = T.rref(m.block_vec, p)
    classes = set()
    for w in m.words:
        ww = [m.vec[w][q] for q in piv]
        j = next((i for i, x in enumerate(ww) if x), None)
        if j is None:
            continue
        s = T.inv(ww[j], p)
        classes.add(tuple(x * s % p for x in ww))
    print(json.dumps({"cap": None if cap > 10**6 else cap, "rank": len(R), "entries": len(m.words),
                      "arcs": len(m.arcs), "blocks": len(m.blocks), "first_level_family": len(classes)}))


if __name__ == "__main__":
    main()
