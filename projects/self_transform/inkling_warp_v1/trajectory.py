"""Build the trajectory runner from the pinned session with two read-only taps."""

from pathlib import Path
import hashlib

root = Path("node_modules/dopplerx/src/inference/pipelines/text")


def insert(file, needle, hook):
    path = root / file
    s = path.read_text()
    if hook not in s:
        assert s.count(needle) == 1
        path.write_text(s.replace(needle, hook + "\n    " + needle))
    print(file, hashlib.sha256(path.read_bytes()).hexdigest())


insert(
    "loop/loop-layer-executor.js",
    "const attnOut = track((await doMatmul(recorder, attnGated,",
    "if (weightLayerId >= 22) globalThis.keyHook?.(recorder,weightLayerId,startPos,numTokens,qWidth,attnGated);",
)
insert(
    "generator/adapters/target-scoring.js",
    "const scored = selectedTokenLogSoftmax(logits, vocabSize, targets);",
    "globalThis.logitHook?.(logits,vocabSize,targets);",
)
s = Path("generate.mjs").read_text()
s = (
    s[: s.index("async function replace(")]
    + s[s.index("const prompts=Object.fromEntries") :]
)
s = s[: s.index(" const probe=prompts")].replace(
    "hash(read('generate.mjs'))", "hash(read('walk.mjs'))"
)
Path("walk.mjs").write_text(
    s
    + Path("walk.inc.js").read_text()
    + "\n}finally{await session?.close();await gpu.close()}\n"
)
