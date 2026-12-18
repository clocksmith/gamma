"""Rebuild every medium arm from its retained lessons using v16's Python reader.

Run with python3 -B independent.py /path/to/plain.desk01/samples.f32.
Only the final scoring stage opens the later grades.
"""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np


HERE = Path(__file__).resolve().parent
V16 = "../inkling_warp_v16/"
QUEUE = V16 + "receipts/queues/plain."
JOBS = [f"j{i:02d}" for i in range(1, 21)]
CONTROLS = ("none", "all", "corrections", "confirmations")


def hashes(data):
    return {path: code for code, path in
            (line.split(maxsplit=1) for line in data.decode().splitlines())}


def pinned(name, pins):
    data = (HERE / name).read_bytes()
    if sha256(data).hexdigest() != pins[name]:
        raise ValueError(f"Input digest mismatch for {name}")
    return data


def recording(sample_file, pins):
    source = pinned(QUEUE + "json", pins)
    data = json.loads(source)
    with ZipFile(BytesIO(pinned(QUEUE + "zip", pins))) as archive:
        checks = hashes(archive.read("stream/checks.sha256"))
        events = archive.read("stream/events.jsonl")
    assert sha256(events).hexdigest() == checks["events.jsonl"]
    raw = sample_file.read_bytes()
    if sha256(raw).hexdigest() != checks["samples.f32"]:
        raise ValueError("Samples do not match the plain recording")
    samples = np.frombuffer(raw, dtype="<f4").reshape(500, 2, 6, 2304)
    assert np.isfinite(samples).all()
    log = list(map(json.loads, events.splitlines()))
    assert data["mode"] == "plain" and log[0]["input"] == sha256(source).hexdigest()
    records = [e for e in log if e["event"] == "predicted"]
    for i, (row, sample) in enumerate(zip(records, samples, strict=True)):
        assert row["offset"] == i * sample.nbytes
        assert row["tag"] == sha256(sample).hexdigest()
        assert row["repeat"] == (i >= 480)
    labels = [e["label"] for e in log if e["event"] == "feedback" and not e["repeat"]]
    assert len(data["feedback"]) == 320
    assert labels == data["feedback"] + [None] * 160
    return data, records[:480], samples[:480]


def predict(reader, data, rows, samples):
    order = reader.order()
    by_job = {job: [] for job in JOBS}
    gaps, base, vectors = [], [], []
    for i, (row, case, sample, (_, job, _)) in enumerate(
            zip(rows, data["cases"], samples, order, strict=True)):
        assert row["i"] == i and row["job"] == job == case["job"]
        by_job[job].append(i)
        gap = [f["scores"][1] - f["scores"][0] for f in row["fields"]]
        answer = "".join(str(int(g > 0)) for g in gap)
        assert answer == "".join(f["chosen"] for f in row["fields"])
        gaps.append(gap)
        base.append(answer)
        vectors.append(reader.coded(reader.vectors(sample), "medium"))

    outputs = {}
    for job, indices in by_job.items():
        train, test = indices[:16], indices[16:]
        assert len(test) == 8 and max(train) < 320 <= min(test)
        labels = data["feedback"]
        corrected = [i for i in train if labels[i] != base[i]]
        confirmed = [i for i in train if labels[i] == base[i]]
        arms = [[], train, corrected, confirmed]
        arms.extend([i for i in train if i != omitted] for omitted in train)
        forecasts = []
        for retained in arms:
            pair = [reader.header("medium", data["profile"], data["jobs"][job], q)
                    for q in range(2)]
            for i in retained:
                pair = [reader.attach(pair[q], labels[i][q], gaps[i][q], vectors[i][q])
                        for q in range(2)]
            answers = []
            for i in test:
                scores = [reader.estimate(pair[q], gaps[i][q], vectors[i][q])
                          for q in range(2)]
                answer = "".join(str(int(s > 0)) for s in scores)
                if not retained:
                    assert answer == base[i]
                if retained == train:
                    prior = rows[i]["proposed"]["medium"]
                    assert answer == prior["prediction"]
                    assert np.allclose(scores, prior["scores"], atol=1e-9, rtol=0)
                    assert prior["checksums"] == [sha256(reader.seal(b)).hexdigest() for b in pair]
                answers.append(answer)
            forecasts.append(answers)
        outputs[job] = ([order[i][2] for i in test],
                        [i in corrected for i in train], forecasts)
    return outputs


def score(outputs, grades):
    truth = {r["id"]: r["truth"] for r in grades}
    assert len(truth) == len(grades) == 160
    assert set(truth) == {rid for ids, _, _ in outputs.values() for rid in ids}
    correct = Counter()
    effects = {k: Counter() for k in ("corrections", "confirmations", "combined")}
    for ids, corrections, arms in outputs.values():
        target = [truth[rid] for rid in ids]
        for name, answers in zip(CONTROLS, arms[:4], strict=True):
            correct[name] += sum(a == y for a, y in zip(answers, target, strict=True))
        for is_correction, omitted in zip(corrections, arms[4:], strict=True):
            lesson = Counter()
            for full, fewer, y in zip(arms[1], omitted, target, strict=True):
                lesson["changed"] += full != fewer
                lesson["fixes"] += full == y and fewer != y
                lesson["losses"] += full != y and fewer == y
            delta = lesson["fixes"] - lesson["losses"]
            lesson["signed_effect"] = delta
            lesson["positive"] = int(delta > 0)
            lesson["neutral"] = int(delta == 0)
            lesson["negative"] = int(delta < 0)
            effects["corrections" if is_correction else "confirmations"].update(lesson)
            effects["combined"].update(lesson)
    return {"correct": correct, "effects": effects}


def main(sample_file):
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    pins = hashes((HERE / "INPUTS.sha256").read_bytes())
    for name in ("PLAN.md", V16 + "chronology.py", V16 + "verify.py", V16 + "replicate.py"):
        pinned(name, pins)
    sys.path.insert(0, str(HERE / V16))
    import replicate

    outputs = predict(replicate, *recording(sample_file, pins))
    codes = "".join(answer for job in JOBS for arm in outputs[job][2] for answer in arm)
    assert len(codes) == 6400 and set(codes) <= {"0", "1"}
    print("predictions_sha256", sha256(codes.encode("ascii")).hexdigest(), flush=True)
    grades = pinned("../local_selection/grades.jsonl", pins)
    print(json.dumps(score(outputs, list(map(json.loads, grades.splitlines()))), sort_keys=True))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
