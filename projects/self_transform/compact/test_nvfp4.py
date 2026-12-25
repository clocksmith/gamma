"""python3 test_nvfp4.py [ROWS.npz]   ROWS holds packed rows of the makers' own experts (sample.py makes it)."""
import sys
import numpy as np
import nvfp4 as n


def rel(a, b):
    return float(np.sqrt(((a - b) ** 2).sum() / (b ** 2).sum()))


def faults(w, s, am, den, other):
    x = n.decode(w, s, am, den); one = w.copy(); one[5, 7] ^= 8
    return {
        "nibbles swapped": n.decode((w << 4 | w >> 4).astype(np.uint8), s, am, den),
        "scale one code down": n.decode(w, s - 1, am, den),
        "rows shifted by one": n.decode(np.roll(w, 1, 0), s, am, den),
        "another expert's largest value": n.decode(w, s, other, den),
        "one sign flipped": n.decode(one, s, am, den),
    }, x


g = np.random.default_rng(1)
x = g.standard_normal((64, 1152)) * .01
w, s, am, den = n.encode(x); y = n.decode(w, s, am, den)
assert rel(y, x) < .12, rel(y, x)
again = n.encode(y, float(den)); assert np.array_equal(again[0], w) and np.array_equal(again[1], s) and again[2] == am
assert rel(n.decode(*n.encode(x, search=12)), x) <= rel(y, x)
bad, ref = faults(w, s, am, den, am * 1.01)
for k, v in bad.items(): assert not np.array_equal(v, ref), k
z = n.encode(np.where(np.arange(1152) < 16, 0, x)); assert not n.decode(*z)[:, :16].any()
print("made-up weights: pass, five planted faults caught")
if len(sys.argv) > 1:
    Z = np.load(sys.argv[1]); same = 0
    for k in [k for k in Z.files if k.endswith(".w")]:
        l, part, e, _ = k.split("."); w, s = Z[k], Z[k[:-1] + "s"]
        if int(l) < 20:
            am, den = Z[f"{l}.{part}.amax"], Z[f"{l}.{part}.den"][0]
            q = n.encode(n.decode(w, s, am[int(e)], den), float(den))
            assert np.array_equal(q[0], w) and np.array_equal(q[1], s) and q[2] == am[int(e)], k; same += 1
            bad, ref = faults(w, s, am[int(e)], den, am[(int(e) + 1) % 128])
            for name, v in bad.items(): assert not np.array_equal(v, ref), (k, name)
        else:
            x = n.decode_mxfp8(w, s)
            print(f"layer {l} {part} expert {e}: change {rel(n.decode(*n.encode(x)), x):.4f}, with the best scale per block {rel(n.decode(*n.encode(x, search=12)), x):.4f}")
    print(same, "of the makers' packed expert matrices came back byte for byte")
