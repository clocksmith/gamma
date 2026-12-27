"""Post-hoc strata only. No classification data enters a predictor."""
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
V2 = ROOT.parent / "enwik9-dict-neural-pilot-v2"
sys.path.insert(0, str(V2))
from mapping import digest, inputs, require  # noqa: E402


def classes(data):
    # The final incomplete line follows the same last-index convention as the spec.
    out = bytearray(len(data))
    for pattern in (rb"<[^<>\n]{0,510}>", rb"&(?:[A-Za-z]{2,8}|#[0-9]{1,6});",
                    rb"([\[\]{}'=])\1+|\|", rb"https?://[^ \]|\n<]*"):
        for m in re.finditer(pattern, data):
            out[m.start():m.end()] = b"\1" * len(m[0])
    start = 0
    for line in data.split(b"\n"):
        end = min(start + len(line) + 1, len(data))
        body = data[start:end-1]
        if (body.startswith((b"*", b"#", b":", b";", b"|", b"!", b"{|"))
                or (body.startswith(b"[[") and body.endswith(b"]]"))
                or (body.lstrip(b" ").startswith(b"<") and body.endswith(b">"))):
            out[start:end] = b"\1" * (end-start)
        start = end
    return out


def repeated(data):
    seen = set()
    out = bytearray(len(data))
    for i in range(len(data)-31):
        key = data[i:i+32]
        if key in seen:
            out[i:i+32] = b"\1"*32
        else:
            seen.add(key)
    return out


def prepare(path, dest):
    train, tune = inputs(path)
    both = train + tune
    ref = json.loads((ROOT / "classes.json").read_bytes())
    markup = classes(both)[len(train):]
    require(digest(markup) == ref["classSha256"], "class")
    print("markup", digest(markup), sum(markup))
    labels = {}
    for key, data in (("cold", tune), ("warm", both)):
        flags = repeated(data)[-len(tune):]
        require(digest(flags) == ref[key]["sha256"], key)
        print(key, digest(flags), sum(flags))
        labels[key] = bytes(2*m+r for m, r in zip(markup, flags, strict=True))
    for key, data in labels.items():
        (dest/key).write_bytes(data)


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), Path(sys.argv[2]))
