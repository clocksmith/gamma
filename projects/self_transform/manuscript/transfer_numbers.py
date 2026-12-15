"""Figures for Appendix M. Reads only public, scored development receipts."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parent.parent / "inkling_warp_v14"
R = ROOT / "receipts"


def events(file, tag, **wanted):
    for line in (R / (file + ".jsonl")).read_text().splitlines():
        row = json.loads(line)
        if row["event"] == tag and all(row[k] == v for k, v in wanted.items()):
            yield row


def one(*args, **kwargs):
    (row,) = events(*args, **kwargs)
    return row


def result(file, arm):
    key = ("direct_" if file == "direct" else "") + arm + ".score.json"
    value = json.loads((R / key).read_text())
    run = one(file, "decode", arm=arm)
    assert value["sha256"]["predictions"] == run["sha"]
    assert value["grid_size"] == 324 and len(value["items"]) == run["count"] == 16
    return value["items"]


def answers(items):
    def passed(q, grammar):
        return q["ended"] and q[grammar + "_grammar"] and q[grammar + "_grid"] == 324

    return tuple(sum(passed(q, key) for q in items.values()) for key in ("native", "alternate"))


def tabulate(rows):
    return "\n".join(" & ".join(map(str, row)) + r" \\" for row in rows)


def transfer_values():
    base = result("reference", "base")
    teacher = result("reference", "teacher")
    rest = result("coverage", "rest")
    assert {k for k, q in rest.items() if q["sha_text"] != teacher[k]["sha_text"]} == {"star"}
    assert [k for k, q in teacher.items() if not q["pass_native"]] == ["studio"]
    assert [k for k, q in rest.items() if not q["pass_native"]] == ["studio"]
    sections = [
        ("reference", "base", "Unedited model"),
        ("reference", "shots", "Four examples"),
        ("reference", "teacher", "Complete specialist"),
        ("coverage", "qkv", "Only queries, keys and values"),
        ("coverage", "rest", "All but queries, keys and values"),
        ("coverage", "attention", "All attention updates alone"),
        ("contest", "wave", "Shared sine lifts"),
        ("contest", "real", "Clipped linear lifts"),
        ("contest", "rank1", "Rank one, eight bits"),
        ("contest", "q2", "Rank four, two bits"),
        ("contest", "vera", "VeRA"),
        ("contest", "columns", "Shared input columns only"),
        ("contest", "fixed", "Raw rows with 32 fixed columns"),
        ("contest", "canonical", "Sorted rows with 32 fixed columns"),
    ]
    table = []
    for file, arm, title in sections:
        items = result(file, arm)
        native, translated = answers(items)
        changed = sum(v["sha_text"] != base[k]["sha_text"] for k, v in items.items())
        if arm not in ("base", "shots"):
            assert one(file, "active", arm=arm)["kept"] == 15
        if file == "contest":
            assert native == 0 and translated in (8, 9, 10)
        table.append([title, native, translated, changed])
    assert table[1][1] == 16 and table[2][1] == table[4][1] == 15
    assert table[3][1] == table[5][1] == 0
    first = one("switches", "ready")
    assert first["bundle"] == 8 + 14464 + 96 * 15 + 32 == 15944
    return dict(
        st14Table=tabulate(table),
        st14Teacher=table[2][1], st14Few=table[1][1], st14Without=table[4][1],
        st14Only=table[3][1], st14Packet=f"{first['bundle']:,}",
        st14TeacherBytes=f"{one('reference', 'teacher')['size']:,}",
        st14OnlyBytes=f"{one('coverage', 'mask', arm='qkv')['active_bytes']:,}",
        st14WithoutBytes=f"{one('coverage', 'mask', arm='rest')['active_bytes']:,}",
    )


def response_values():
    table = []
    for arm, label in [
        ("wave", "Sine lifts"),
        ("real", "Clipped linear lifts"),
        ("rank1", "Rank one"),
        ("q2", "Rank four"),
        ("vera", "VeRA"),
        ("columns", "Input columns only"),
        ("fixed", "Fixed columns"),
        ("canonical", "Sorted rows"),
    ]:
        row = one("contest", "response", arm=arm)
        scores = []
        for i, (err, site) in enumerate(zip(row["errors"], row["sites"], strict=True)):
            assert site["site"] == 4 * (i // 3) + i % 3
            p = site["target_power_ratio"]
            cosine = (1 + p - err) / (2 * p**.5)
            assert p > 0 and 1 - err - 1e-6 <= cosine**2 <= 1.00001
            scores.append(cosine)
        assert len(scores) == 72
        recovery = 1 - mean(row["errors"])
        scaled = mean(c*c for c in scores)
        table.append([label, f"{mean(scores):.3f}", f"{100*recovery:.2f}", f"{100*scaled:.2f}"])
    wave = one("contest", "response", arm="wave")["sites"]
    assert all(len({q["probe"] for q in wave[j::3]}) == 24 for j in range(3))
    limits = [max(q["rank_upper"] for q in wave[j::3]) for j in range(3)]
    return dict(st14Angles=tabulate(table), st14Before=table[0][-2], st14Oracle=table[0][-1],
                st14Probe=f"{100*mean(q['top4'] for q in wave):.2f}",
                st14Q=f"{limits[0]:,}", st14K=f"{limits[1]:,}", st14V=f"{limits[2]:,}")


def switch_values():
    opened = one("switches", "ready")
    end = one("switches", "integrity")
    assert opened["bf16"] == end["bf16"] and opened["original"] == end["restored"]
    assert opened["manifest_words"] == 24 * (3072 + 1024 + 1024 + 128) * 2304
    assert opened["live"] == 4 * opened["manifest_words"]
    assert {(q["cause"], q["site"], q["mutated_bytes"]) for q in events("switches", "refusal")} == {
        ("overflow", 95, 0), ("nonfinite", 95, 0)}
    trace = list(events("switches", "switch"))
    times = trace[4:]
    assert len(times) == end["measured"] == 100
    assert sum(s["old"] == "ABC" and s["new"] == "BC" and
               s["sha"] == trace[0]["sha"] for s in times) == end["peels"] == 10
    verified = [s["verified_ms"] for s in times]
    raw = [s["ms"] for s in times]
    single = one("switches", "single", arm="A")["timings"][0]
    assert single["skipped"] + single["eligible"] == opened["manifest_words"] // 2
    return dict(
        st14Words=f"{opened['manifest_words']:,}", st14BF=f"{opened['live']//2:,}",
        st14FP=f"{opened['live']:,}", st14Skip=f"{single['skipped']:,}",
        st14Raw=f"{median(raw):,.0f}", st14Read=f"{median(verified):,.0f}",
        st14Max=f"{max(verified):,.0f}",
    )


def vocabulary_values():
    data = json.loads((R / "calls.json").read_text())
    old, new = data["archive"], data["replay"]
    passed = {arm: set(v["passed"]) for arm, v in old["arms"].items()}
    a, b = passed["lora_r4_2b"], passed["lora_r32_fp32"]
    assert [len(a&b), len(a-b), len(b-a), 128-len(a|b)] == [23, 4, 15, 86]
    assert len(set.union(*passed.values())) == old["oracle"] == 48
    assert old["names"] == 16 and old["slots"] == 19 and old["slot_coverage"] == 31
    rows = []
    altered = 0
    for arm, label in [("base", "Base"), ("lora_r4_2b", "Rank 4"), ("lora_r32_fp32", "Rank 32")]:
        assert one("vocabulary", "active", arm=arm)["sha"] == old["arms"][arm]["model_effect"]
        altered += len(new[arm]["original"]["changed_tokens_cases"])
        for cond, names in [("original", "None"), ("intents", "Intent"), ("slots", "Argument"), ("both", "Both")]:
            score = new[arm][cond]
            assert one("vocabulary", "result", arm=arm, condition=cond)["sha"] == score["digest"]
            ids = {key: set(v) for key, v in score["rows"].items()}
            assert ids["intent"] & ids["suffix"] == ids["exact"]
            rows.append([label, names] + [len(ids[k]) for k in ("intent", "values", "suffix", "exact")])
    solved = set().union(*(q["rows"]["exact"] for views in new.values() for q in views.values()))
    assert altered == 0 and (rows[1][-1], rows[2][-1]) == (0, 0)
    assert one("vocabulary", "active", arm="lora_r32_fp32")["lost"] == ["keep-06", "keep-11"]
    assert one("vocabulary", "attribution", site=3, mode="only")["lost"] == ["keep-11"]
    assert one("vocabulary", "attribution", site=3, mode="omit")["lost"] == ["keep-00", "keep-11"]
    return dict(
        st14Calls=tabulate(rows), st14Changes=altered,
        st14Calls4=len(a), st14Calls32=len(b), st14Union=old["oracle"],
        st14Intents=rows[1][2], st14Suffix=rows[2][4], st14Joint=rows[3][-1],
        st14Unsolved=32-len(solved),
    )


def direct_values():
    rows = []
    base = {k for k, v in result("reference","base").items() if v["pass_alternate"]}
    assert len(base) == 9
    selections = {}
    for arm, label in [("wave", "Sine lifts"), ("real", "Clipped linear lifts"), ("rank1", "Rank one"),
                       ("q2", "Rank four"), ("vera", "VeRA")]:
        vals = list(events("direct", "validation", arm=arm))
        assert [v["step"] for v in vals] == [8, 16]
        best = min(vals, key=lambda v: v["loss"])
        packet = (ROOT / "task_packets" / (arm + ".bin")).read_bytes()
        active = one("direct", "active", arm=arm)
        assert len(packet) == 15944 and sha256(packet).hexdigest() == active["packet"] == best["packet"]
        selections[arm] = best["loss"]
        items = result("direct", arm)
        counts = answers(items)
        successes = {k for k, v in items.items() if v["pass_alternate"]}
        if arm == "wave":
            assert counts == (1,3) and successes < base
            wave = items
        if arm == "real":
            assert sum(v["sha_text"] != wave[k]["sha_text"] for k,v in items.items()) == 8
            assert all(v[g] == wave[k][g] for k,v in items.items()
                       for g in ("pass_native","pass_alternate"))
        if arm == "q2":
            assert counts == (0,10) and successes > base
        if arm == "rank1":
            teacher = result("reference", "teacher")
            native = {k for k, v in items.items() if v["pass_native"]}
            original = {k for k, v in teacher.items() if v["pass_native"]}
            assert counts == (15, 15) and native == successes and native > base
            assert native - original == {"studio"} and original - native == {"star"}
            assert items["star"]["native_grid"] == 22
            shared = len(native & original)
        assert active["kept"] == 15
        rows.append([label, *(f"{v['loss']:.3f}" for v in vals), best["step"], *counts, active["kept"]])
    assert selections["wave"] < selections["q2"]
    return dict(st14Direct=tabulate(rows), st14RankOne=rows[2][4], st14Sine=rows[0][4],
                st14Shared=shared)


def partner_values():
    synthetic = [json.loads(s) for s in (ROOT/"screen.jsonl").read_text().splitlines()]
    comparisons = []
    for arm, name in (("q2_post", "Two-bit rank four, rounded after fitting"),
                      ("q2", "Two-bit rank four, rounded during fitting"),
                      ("vera", "VeRA"), ("wave", "Sine lifts")):
        pair = []
        for tag in ("self_attn.k_proj.linear.weight", "mlp.gate.weight"):
            rows = [q for q in synthetic if q["event"] == "score" and q["arm"] == arm and q["site"] == tag]
            assert sorted(q["seed"] for q in rows) == [10,11,12]
            assert all(abs(q["ce"]+q["drift"]**2-q["objective"]) < 1e-4 for q in rows)
            pair.append(f"{mean(q['objective'] for q in rows):.2f}")
        comparisons.append((name, *pair))
    table = []
    for arm, title in [("wave","Original partners"), ("structured","Rows and columns shuffled"),
                       ("entries","Entries shuffled"), ("gaussian","Gaussian partners"),
                       ("real","Clipped linear lifts"), ("vera","VeRA")]:
        original = [one("fits","selected",family=f,arm=arm)["mean"] for f in range(3)]
        gains = []
        for seed in range(1407,1412):
            rows = [one("stability","repeat",family=f,arm=arm,seed=seed) for f in range(3)]
            if seed == 1407:
                for row,s in zip(rows,original,strict=True):
                    assert abs(row["smooth"]-s) < 1.e-7
            gains.append(100*(1-mean(q["average"] for q in rows)))
        if arm == "wave":
            reference = gains
        wins = sum(x > y for x,y in zip(gains, reference, strict=True))
        table.append((title, f"{100*(1-mean(original)):.2f}", f"{mean(gains):.2f}",
                      wins if arm != "wave" else "---"))
    concentrations = []
    for family in range(3):
        top = one("stability","target_rank",family=family)["top4"]
        assert len(top) == 24 and all(0 <= v <= 1.000001 for v in top)
        concentrations.append(f"{100*mean(top):.1f}")
    return dict(st14Repeats=tabulate(table), st14Screen=tabulate(comparisons),
                st14Q4=concentrations[0], st14K4=concentrations[1], st14V4=concentrations[2])
