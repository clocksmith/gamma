"""Static control for Reploid. Read a checkout and a tokenizer, execute no tools."""

from pathlib import Path
from hashlib import sha256
import itertools
import json
import re
import subprocess
import sys

NO_SCHEMA = {
    "Grep": (
        {"pattern": str, "path": str, "recursive": bool, "ignoreCase": bool},
        ["pattern"],
    ),
    "Find": ({"path": str, "name": str}, []),
    "Head": ({"path": str, "lines": int}, ["path"]),
    "Tail": ({"path": str, "lines": int}, ["path"]),
}


def attach(v):
    c = dict(v)
    if c["name"] in NO_SCHEMA:
        assert "inputSchema" not in c
        cols, req = NO_SCHEMA[c["name"]]
        c["inputSchema"] = {
            "type": "object",
            "properties": {
                k: {"type": {str: "string", bool: "boolean", int: "number"}[z]}
                for k, z in cols.items()
            },
        }
        if req:
            c["inputSchema"]["required"] = req
    return c


def structural(v):
    if type(v) is list:
        return [structural(a) for a in v]
    if type(v) is dict:
        return {
            k: structural(x)
            for k, x in v.items()
            if not (k == "description" and isinstance(x, str))
        }
    return v


def pack(v):
    # Form a short directory with field types, default, enums and capability metadata.
    if v["type"] == "object":
        return (
            "{"
            + ",".join(
                k + ("" if k in v.get("required", []) else "?") + pack(x)
                for k, x in v.get("properties", {}).items()
            )
            + "}"
        )
    if v["type"] == "array":
        return "[" + pack(v["items"]) + "]"
    if "enum" in v:
        return "(" + "|".join(v["enum"]) + ")"
    return {"string": "", "number": "#", "boolean": "!"}[v["type"]] + (
        "=" + json.dumps(v["default"]) if "default" in v else ""
    )


def encode(t):
    return (
        t["name"]
        + (
            " R"
            if t.get("readOnly")
            else (" " + ",".join(t["capabilities"]) if "capabilities" in t else "")
        )
        + pack(t["inputSchema"])
    )


LEGEND = "R readOnly. vfs:write,tool:load capabilities. ? optional, # number, ! boolean, {} object, [] array, (a|b) enum, = default, others strings.\n"


def decode(line):
    body = line

    def take(p):
        nonlocal body
        if m := re.match(p, body):
            body = body[len(m[0]) :]
            return m[0]
        return ""

    def need(p):
        v = take(p)
        if not v:
            raise ValueError(body)
        return v

    def schema():
        if take(r"\{"):
            r = {"type": "object"}
            required = []
            while not take("}"):
                k = need("[a-zA-Z]+")
                if not take(r"\?"):
                    required.append(k)
                r.setdefault("properties", {})[k] = schema()
                if not body.startswith("}"):
                    need(",")
            if required:
                r["required"] = required
            return r
        if take(r"\["):
            sub = schema()
            need(r"\]")
            return {"type": "array", "items": sub}
        r = {"type": "number" if take("#") else "boolean" if take("!") else "string"}
        if take(r"\("):
            r["enum"] = need("[a-z|]+").split("|")
            need(r"\)")
        if take("="):
            r["default"] = json.loads(need(r"false|true|\d+"))
        return r

    t = {"name": need("[a-zA-Z]+")}
    if take(" R"):
        t["readOnly"] = True
    elif take(" "):
        t["capabilities"] = need("[a-z,:]+").split(",")
    t["inputSchema"] = schema()
    t["inputSchema"].setdefault("properties", {})
    assert not body
    return t


def measure(root, file, version=None, tools=()):
    from tokenizers import Tokenizer

    assert (
        sha256(file.read_bytes()).hexdigest()
        == "b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04"
    )
    tok = Tokenizer.from_file(str(file))

    def stat(x):
        v = tok.encode(x, add_special_tokens=False).ids
        assert tok.decode(v, skip_special_tokens=False) == x
        return {
            "bytes": len(x.encode()),
            "tokens": len(v),
            "sha256": sha256(x.encode()).hexdigest(),
        }

    def fmt(x):
        return json.dumps(x, ensure_ascii=False, separators=(",", ":"))

    extra = Path(__file__).with_name("directory_tools.mjs")
    v = json.loads(subprocess.check_output(["node", str(extra), str(root)]))
    items = v.pop("catalog")
    assert v["inferred"] == {k: list(q[0]) for k, q in NO_SCHEMA.items()}
    assert v["parser"] == "7.29.15"
    complete = [attach(t) for t in items]
    sig = "\n".join(encode(t) for t in complete)
    full = "\n".join(encode(t) + " " + t["description"] for t in complete)
    rebuilt = [decode(line) for line in sig.splitlines()]
    assert rebuilt == [structural(t) for t in complete]
    for line, t in zip(full.splitlines(), complete, strict=True):
        prefix, descr = line.split("} ", 1)
        assert decode(prefix + "}") == structural(t) and descr == t["description"]
    bare = [len(t["inputSchema"]["properties"]) for t in rebuilt]
    assert len(bare) == len({t["name"] for t in items}) == 18 and sum(bare) == 77
    pairs = [
        stat(fmt([a, b]))["tokens"] for a, b in itertools.permutations(complete, 2)
    ]
    blocks = {
        "metadata": fmt(items),
        "augmented": fmt(complete),
        "structure": LEGEND + sig,
        "directory": LEGEND + full,
    }
    v["measurement"] = {k: stat(x) for k, x in blocks.items()}
    v["tools"] = {
        t["name"]: [n, stat(fmt(t))["tokens"]]
        for t, n in zip(complete, bare, strict=True)
    }
    fields = {
        t["name"]: {
            p: d["description"]
            for p, d in t["inputSchema"]["properties"].items()
            if "description" in d
        }
        for t in complete
    }
    assert sum(len(q) for q in fields.values()) == 67
    for t, b in zip(complete, rebuilt, strict=True):
        b["description"] = t["description"]
        for k, h in fields[t["name"]].items():
            b["inputSchema"]["properties"][k]["description"] = h
    assert complete == rebuilt

    def detail(t):
        return (
            "\n"
            + t["name"]
            + " "
            + t["description"]
            + "\n"
            + "\n".join(p + " " + d for p, d in fields[t["name"]].items())
        )

    for t in complete:
        header, *lines = detail(t)[1:].strip().splitlines()
        assert header.split(" ", 1) == [t["name"], t["description"]]
        assert dict(x.split(" ", 1) for x in lines) == fields[t["name"]]
    sizes = [stat(LEGEND + sig + detail(x))["tokens"] for x in complete]
    v["structure_and_help_max"] = max(sizes)
    v["structure_and_help_pair_max"] = max(
        stat(LEGEND + sig + detail(a) + detail(b))["tokens"]
        for a, b in itertools.permutations(complete, 2)
    )
    v["ordered_pairs"] = [len(pairs), max(pairs)]
    v["structure_and_one_max"] = max(
        stat(LEGEND + sig + "\n" + fmt(t))["tokens"] for t in complete
    )
    if version is None:
        return v
    if version == "help":
        names = {t["name"]: t for t in complete}
        if not (
            1 <= len(tools) <= 2
            and len(set(tools)) == len(tools)
            and set(tools) <= names.keys()
        ):
            raise ValueError("Specify one or two distinct tool names")
        return blocks["structure"] + "".join(detail(names[n]) for n in tools)
    if version not in blocks or tools:
        raise ValueError(
            "Expected metadata, augmented, structure, directory, or help TOOL [TOOL]"
        )
    return blocks[version]


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    repo, tokenizer, *prompt = sys.argv[1:]
    result = measure(
        Path(repo), Path(tokenizer), prompt[0] if prompt else None, prompt[1:]
    )
    if prompt:
        sys.stdout.buffer.write(result.encode())
    else:
        print(json.dumps(result, sort_keys=True, indent=2))
