"""Only the two authorized slices and a canonical S/B wire representation."""
import hashlib
import json
import struct
import subprocess
from array import array
from pathlib import Path

HERE = Path(__file__).resolve().parent
END = 320
B = 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, what):
    if not ok:
        raise ValueError(what)


FROZEN = json.loads((HERE / "freeze.json").read_text())
for name in ("experiment.json", "PLAN.md"):
    require(digest((HERE / name).read_bytes()) == FROZEN[name], name)
SPEC = json.loads((HERE / "experiment.json").read_text())


def inputs(path):
    require(path.stat().st_size == SPEC["corpus"]["bytes"], "corpus size")
    slices = []
    with path.open("rb", buffering=0) as src:
        for key in ("train", "tune"):
            split = SPEC["corpus"]["splits"][key]
            require(src.tell() == split["start"] and split["end"] <= 3000000, "range")
            data = src.read(split["end"] - split["start"])
            require(digest(data) == split["sha256"], key)
            slices.append(data)
    return slices


def parse(data, words):
    trie = {}
    for idx, word in enumerate(words):
        node = trie
        for b in word:
            node = node.setdefault(b, {})
        node.setdefault(None, idx)
    ids = array("H")
    i = 0
    while i < len(data):
        node = trie[data[i]]
        best = node[None]
        j = i + 1
        while j < len(data) and data[j] in node:
            node = node[data[j]]
            best = node.get(None, best)
            j += 1
        ids.append(best)
        i += len(words[best])
    return ids


def vocabularies(s, b):
    require(len(s) == 258 and s[:2] == struct.pack("<H", END), "S count")
    require(b[:2] == struct.pack("<H", B), "B count")
    small = [bytes([i]) for i in range(256)]
    broad = small.copy()
    for left, right in struct.iter_unpack("<HH", s[2:]):
        require(max(left, right) < len(small), "merge parent")
        small.append(small[left] + small[right])
        require(len(small[-1]) <= 16, "merge length")
    i = 2
    while i < len(b):
        n = b[i]
        i += 1
        require(2 <= n <= 16 and i+n <= len(b), "B length")
        broad.append(b[i:i+n])
        i += n
    require(len(set(broad)) == len(broad) == B and broad[:END] == small, "B literals")
    return small, broad


def wire_map(small, broad):
    out = bytearray()
    for word in broad:
        path = (*parse(word, small), END)
        out.extend(struct.pack(f"<B{len(path)}H", len(path), *path))
    return bytes(out)


class Vocabulary:
    def __init__(self, s, b, mapping):
        self.small, self.words = vocabularies(s, b)
        self.regions = {"S": s, "B": b, "map": mapping}
        self.paths = []
        self.nodes = {}
        offset = 0
        for token, word in enumerate(self.words):
            require(offset < len(mapping), "missing route")
            n = mapping[offset]
            offset += 1
            require(2 <= n <= 17 and offset+2*n <= len(mapping), "route length")
            path = struct.unpack_from(f"<{n}H", mapping, offset)
            offset += 2*n
            require(path[-1] == END and path[:-1] == tuple(parse(word, self.small)),
                    "noncanonical path")
            require(b"".join(self.small[x] for x in path[:-1]) == word, "path mismatch")
            self.paths.append(path)
            for i, action in enumerate(path):
                node = self.nodes.setdefault(path[:i], {})
                if action == END:
                    require(END not in node, "duplicate route")
                    node[action] = token
                else:
                    node[action] = None
        require(offset == len(mapping), "trailing map bytes")
        self.forks = {p: tuple(sorted(a)) for p, a in sorted(self.nodes.items())
                      if len(a) > 1}
        # Each training event knows only the completed history and current prefix.
        self.choices = [[(path[:i], a) for i, a in enumerate(path) if path[:i] in self.forks]
                        for path in self.paths]
        require(list(self.inverse(a for path in self.paths for a in path)) == list(range(B)),
                "exhaustive inverse")

    def inverse(self, actions):
        prefix = ()
        for a in actions:
            node = self.nodes[prefix]
            require(a in node, "invalid edge")
            if a == END:
                yield node[a]
                prefix = ()
            else:
                prefix += (a,)
        require(not prefix, "unterminated path")

    def tokenize(self, data):
        ids = parse(data, self.words)
        restored = bytearray()
        paths = (a for i in ids for a in self.paths[i])
        for token in self.inverse(paths):
            restored.extend(self.words[token])
        require(restored == data, "raw inverse")
        return ids


def learn(exe, train):
    data = subprocess.check_output([exe], input=train)
    s, b = data[:258], data[258:]
    return Vocabulary(s, b, wire_map(*vocabularies(s, b)))
