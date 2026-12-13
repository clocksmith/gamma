import json, sys

data = json.load(open(sys.argv[1]))
obs = [r for r in map(json.loads, open(sys.argv[2])) if r["type"] == "decision"]
assert [r["id"] for r in obs] == list(range(len(data)))
assert sum(1 for r in data if r["part"] == "fit") == 8
print(
    json.dumps(
        [
            dict(id=r["id"], y=1 if r["gold"] == "YES" else -1, key=o["key"])
            for r, o in zip(data, obs)
            if r["part"] == "fit"
        ]
    )
)
