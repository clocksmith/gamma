"""Recover an ordinary field checker from the same single file as the attention edit."""

import json
import sys
import zlib
from hashlib import sha256
from pathlib import Path

from bound_book import HEADER, expand
from bound_run import PIN
from desk_serve import load
from desks import END, HEAD, INPUT, JUDGE, MODEL, TAIL, TOKEN, USER, key
from lookup import makebook, matches, modify, predictions
from recount import RAW, read
from tokenizers import Tokenizer


def application(blob, setting):
    assert sha256(blob).hexdigest() == PIN and 0 <= setting < 24
    data = blob + bytes([setting])
    return data + sha256(data).digest()


def restore(tok, program):
    assert len(program) == 15967 and sha256(program[:-32]).digest() == program[-32:]
    setting = program[-33]
    blob = program[:-33]
    assert application(blob, setting) == program
    use_edit, setting = divmod(setting, 12)
    lang, rank, edit = expand(tok, blob)
    _, _, size, _ = HEADER.unpack_from(blob)
    head, tail, groups = json.loads(zlib.decompress(blob[HEADER.size : HEADER.size + size]))
    fit = [
        dict(action=a, text=q, args=fields)
        for d, actions in groups
        for a, rows in actions
        for q, fields, pos in rows
    ]
    assert head == HEAD and tail == TAIL and len(fit) == 192
    book = makebook(fit)
    lo, hi = [(0, 0), (1, 1), (0, 2)][setting // 4]
    how = ["gaps", "label", "gaplabel", "replace"][setting % 4]

    def run(text, title, pairs):
        return modify(text, pairs, matches(book, text, title, lo, hi), how)

    def prompt(d, text):
        prefix, nearest = rank[d]

        def ask(v):
            return USER + v + END + MODEL

        if not use_edit:
            for ex in nearest(dict(text=text))[:4]:
                prefix += ask(ex["text"]) + ex["target"] + END
        return list(lang.tokens(prefix + ask(text)))

    return lang, prompt, edit if use_edit else None, run


def main(program_dir, source, raw_dir, tokenizer, usual):
    assert __debug__
    f = program_dir.read_bytes()
    assert sha256(tokenizer.read_bytes()).hexdigest() == TOKEN
    tok = Tokenizer.from_file(str(tokenizer))
    raw = read(raw_dir / "slot-inputs.json")
    assert key(raw) == INPUT
    data = {r["case"]: r for r in raw["dev"]}
    tasks = load(source)
    originals = predictions(usual, tok, data)
    result = []
    for choice in range(24):
        program = application(f, choice)
        lang, prompt, edit, run = restore(tok, program)
        how = "near" if edit is None else "shared"
        control = "near" if edit is None else "catalog"
        for d, x in tasks.items():
            for q in x["dev"][control]:
                assert prompt(d, data[q["case"]]["text"]) == q["ids"]
        calls = {}
        for k, (a, vals) in originals[how].items():
            after = run(data[k]["text"], a, vals)
            calls[k] = (a, after)
        result.append((sha256(program).hexdigest(), {how: calls}))
    gold = read(raw_dir / "slot-judge.json")
    assert key(gold) == JUDGE
    scored = read(RAW / "lookup.json")["items"]
    assert len(gold["dev"]) == len(scored) == 128
    final = []
    for j, (digest, policies) in enumerate(result):
        db = ("action", "domain", "fallback")[(j % 12) // 4]
        rows = []
        for how, answers in policies.items():
            ids = set()
            for ref in gold["dev"]:
                k = ref["case"]
                a, vals = answers[k]
                ans = a + "".join("|" + x + "=" + y for x, y in vals)
                ok = ans == ref["target"]
                assert ok == scored[key(k)]["repair"][how][db][j % 4]
                if ok:
                    ids.add(key(k))
            rows.append((how, len(ids), key(sorted(ids))))
        final.append((j, digest, rows))
    print(json.dumps(final, separators=(",", ":")))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
