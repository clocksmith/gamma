"""Recover the same two application rules after each new matched generation on Mars."""

from hashlib import sha256
import json
from pathlib import Path
import sys

from tokenizers import Tokenizer

from bound_report import analyze
from call_language import Language, END
from desk_grade import charge, compare
from desk_serve import load
from desks import DESKS, INPUT, JUDGE, TOKEN, key
from lookup import DOM, makebook, matches, modify
from phrase_packet import assemble, compare_books, recover
from pointer_report import audit
from recount import RAW, read
from repair_book import application, restore


def prepare(tok, source, folder):
    tasks = load(source)
    lang = Language(tok, tasks)
    inputs = read(folder / "slot-inputs.json")
    assert key(inputs) == INPUT
    data = {r["case"]: r["text"] for r in inputs["dev"]}
    fit = []
    for a in DOM:
        rows = sorted(
            (r for r in inputs["fit"] if r["action"] == a),
            key=lambda r: key(["desks-v1", r["case"]]),
        )
        fit.extend(rows[:6])
    assert len(fit) == 192 and len(data) == 128
    return tasks, lang, data, fit


def adapted(lang, fit, raw, choice):
    packet = assemble(fit, raw, choice)
    copied, tag, book, prompt = recover(packet)
    assert copied == raw and choice == tag and copied[12:951] == lang.schema
    assert compare_books(makebook(fit), book) == 18354 and sum(map(len, book)) == 772

    def ask(d, text):
        return list(lang.tokens(prompt(d, text)))

    def fix(text, title, pairs):
        i, j, how = {6: (1, 1, "gaplabel"), 11: (0, 2, "replace")}[tag]
        return modify(text, pairs, matches(book, text, title, i, j), how)

    return packet, ask, fix


def examples(lang, blob, mode, choice):
    body = blob + bytes([("earlier", "turn").index(mode), choice])
    packet = body + sha256(body).digest()
    assert sha256(packet[:-32]).digest() == packet[-32:]
    code, tag = packet[-34:-32]
    assert ("earlier", "turn")[code] == mode and tag in (6, 11)
    _, ask, _, fix = restore(lang.tok, application(packet[:-34], tag))
    book, _, edit, _ = restore(lang.tok, application(packet[:-34], tag + 12))
    assert book.schema == lang.schema and edit is not None
    return packet, ask, fix


def corrected(root, tasks, lang, data, events, mode, records, catalog, program):
    packet, ask, fix = program
    calls = {}
    index = {q["case"]: q for q in records["items"]}
    for d in DESKS:
        arm = d + "_" + mode
        src = tasks[d]["dev"][catalog]
        (e,) = [x for x in events if x["event"] == "decode" and x["arm"] == arm]
        contents = (root / (arm + ".private")).read_bytes()
        assert e["inputs"] == key(src) and sha256(contents).hexdigest() == e["output"]
        answers = json.loads(contents)
        charge(src, answers, events, arm)
        for row in src:
            k = row["case"]
            seq = data[k]
            assert (
                ask(d, seq) == row["ids"] and k not in calls and answers[k][-1] == END
            )
            text = lang.text(answers[k][:-1])
            assert key(text) == index[key(k)]["answer"]
            title, *parts = text.split("|")
            assert DOM[title] == d
            pairs = [tuple(field.split("=", 1)) for field in parts]
            fields = fix(seq, title, pairs)
            calls[k] = title + "".join(
                "|" + role + "=" + value for role, value in fields
            )
    assert calls.keys() == data.keys()
    return dict(
        size=len(packet), digest=sha256(packet).hexdigest(), calls=key(calls)
    ), calls


def run(work, source, folder, tokenizer, bundle):
    assert __debug__ and sha256(tokenizer.read_bytes()).hexdigest() == TOKEN
    tasks, lang, data, fit = prepare(
        Tokenizer.from_file(str(tokenizer)), source, folder
    )
    programs = {}
    for kind in ("stages", "regular"):
        label = kind + "01"
        mode, records, events = audit(label)
        raw = (RAW / (label + "_" + kind + ".bin")).read_bytes()
        for tag in (11, 6):
            programs[mode, tag] = corrected(
                work / label,
                tasks,
                lang,
                data,
                events,
                mode,
                records,
                "catalog",
                adapted(lang, fit, raw, tag),
            )
    _, events, grouped = analyze("bound01")
    for mode in ("earlier", "turn"):
        for tag in (6, 11):
            programs[mode, tag] = corrected(
                work / "bound01",
                tasks,
                lang,
                data,
                events,
                mode,
                grouped[mode],
                "near",
                examples(lang, bundle.read_bytes(), mode, tag),
            )
    judge = read(folder / "slot-judge.json")
    assert key(judge) == JUDGE
    result = []
    for (mode, tag), (row, calls) in programs.items():
        marked = [compare(calls[r["case"]], True, r) for r in judge["dev"]]
        assert all(x["valid"] for x in marked)
        ok = sorted(x["case"] for x in marked if x["exact"])
        fields = sorted(x["case"] for x in marked if x["fields"])
        result.append(dict(mode=mode, rule=tag, exact=ok, fields=fields, **row))
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
