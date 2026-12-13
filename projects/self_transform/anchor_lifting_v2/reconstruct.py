"""Post-freeze mechanical audit. Requires only the checkpoint, programs and reference hashes."""

from pathlib import Path
import json
from time import perf_counter
from lift import Stack, propose, unpack, pack
from model import t, Qwen, sha


def main(root):
    saved = json.loads((root / "stack.json").read_text())
    raw = json.loads((root / "screen" / "selection.json").read_text())
    model = Qwen()
    edits = Stack(model)
    assert edits.base == raw["base"] == saved["hashes"]["base1"]
    replay = []
    identical = 0
    for skill, arms in raw["arms"].items():
        for arm, info in arms.items():
            p = bytes.fromhex(info["packet"])
            rows, mode, sign, sites = unpack(p)
            assert pack(rows, mode, sign, sites) == p and sites == 2
            try:
                unpack(p[:-1] + bytes([p[-1] ^ 1]))
            except AssertionError:
                pass
            else:
                raise ValueError("damaged packet accepted")
            if mode == 3:
                a, b = propose(model, 23, rows, 3)
                w = model.down(23) + sign * 0.12 * (a @ b.T)
            else:
                edits.move([p])
                w = model.down(23)
            target = next(c for c in info["candidates"] if c["sign"] == sign)
            assert sha(w.numpy()) == target["digest"]
            identical += 1
            edits.move([])
            if arm != "anchor":
                continue
            for ids, i, y, z in rows:
                # Perturb every later input while preserving sequence length and prefix.
                # A masked implementation must leave the captured key unchanged.
                altered = ids[: i + 1] + [(v + 1) % 248320 for v in ids[i + 1 :]]
                a = model.prefix(ids, 23, True)
                b = model.prefix(altered, 23, True)
                assert all(t.equal(x[i], u[i]) for x, u in zip(a, b))
                replay.append(
                    dict(
                        skill=skill,
                        tokens=len(ids),
                        key_at=i,
                        later=len(ids) - i - 1,
                        target=model.tok.decode([y]),
                        alternative=model.tok.decode([z]),
                        key_sha=sha(a[1][i].numpy()),
                        changed_suffix_sha=sha(b[1][i].numpy()),
                    )
                )
    a, b = map(bytes.fromhex, saved["programs"])
    n = 0
    for old, programs in zip(
        saved["log"], [[a], [a, b], [b], [], [b], [b, a], [a], []], strict=True
    ):
        assert edits.move(programs) == old["hashes"]
        assert edits.log[-1]["steps"] == old["steps"]
        n += len(old["steps"])
    # Negative control. Try subtracting A while B is still active upstream.
    edits.move([b])
    ref = [edits.q[i].clone() for i in (22, 23)]
    edits.move([a, b])
    rows, mode, sign, _ = unpack(a)
    for layer in (22, 23):
        edits.update(layer, propose(model, layer, rows, mode), -sign)
    damage = [int((edits.q[i] != q).sum()) for i, q in zip((22, 23), ref)]
    # This deliberately invalid transient stack is discarded with this process.
    return dict(
        selected_weight_hashes=identical,
        checksummed_corruption_rejections=identical,
        support_suffix_checks=replay,
        intermediate_steps=n,
        naive_remove_A_wrong_elements=damage,
        quantized_elements_per_matrix=ref[0].numel(),
    )


if __name__ == "__main__":
    import sys

    start = perf_counter()
    result = main(Path(sys.argv[1]))
    result["seconds"] = perf_counter() - start
    print(json.dumps(result, indent=2))
