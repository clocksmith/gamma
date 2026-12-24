import sys, math, json; sys.path.insert(0, "."); import exact_ising as e
def brute(n, edges, fields):
    J = [(i, j, round(1000 * c)) for i, j, c in edges]; h = [round(1000 * x) for x in fields]; w = []
    for k in range(1 << n):
        s = [1 if k >> i & 1 else -1 for i in range(n)]; w.append(sum(c * s[i] * s[j] for i, j, c in J) + sum(a * b for a, b in zip(h, s)))
    top = max(w); z = math.log(math.fsum(math.exp((x - top) / 1000) for x in w)) + top / 1000
    return {"energy": -top / 1000, "ground_states": sorted(str(k) for k, x in enumerate(w) if x == top), "gap": (top - max(x for x in w if x < top)) / 1000, "log_z": z}
for a in sys.argv[1:]:
    n, seed = map(int, a.split(":")); ed, f = e.instance(n, seed, 0.5, 1.2); b = brute(n, ed, f)
    for z in (20, 3):
        e.Z_BOUND = z; g = e.run_ground(n, ed, f); ok = all(g[k] == b[k] for k in ("energy", "ground_states", "gap")); print(n, seed, "z", z, "width", g["width"], "split", g["split_buckets"], "nodes", g["nodes"], g["count_nodes"], "ground ok", ok)
        assert ok, (g, b)
    s = e.run_sum(n, ed, f); assert s["sample_best"] <= -b["energy"]; print("   log Z difference %.2g" % (s["log_z"] - b["log_z"])); assert abs(s["log_z"] - b["log_z"]) < 1e-10
