"""Export the original 48 labeled supports without vectors, scores or test keys."""

import json

support = json.load(open("support.json"))
blocks = {
    r["id"]: r["block"] for r in json.load(open("examples.json")) if r["pair"] < 3
}
assert support.keys() == blocks.keys()
seen = set()
for r in map(json.loads, open("base.jsonl")):
    if r.get("id") not in support:
        continue
    i = r["id"]
    seen.add(i)
    print(json.dumps(dict(block=blocks[i], id=i, gold=support[i], answer=r["answer"])))
assert seen == support.keys()
