"""Gate 0 on sealed, fictional local histories. Uses the staged Inkling CPU runtime."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from types import SimpleNamespace

from generation import action, fail, renderer, run_turn

COUNTS = {"stall": 32, "progress": 16, "retention": 32}
TEACHER = "Chris0105/Inkling-2-Mini-AntiLoop-LoRA"
REVISION = "a530cd43104fd80b6759d48cd582a4430c3810ee"
LOCAL_TOOL = re.compile(r"(advance|inspect_status|read_log|inspect_preview|stop)")


def read_panel(path, expected):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        fail("Sealed input hash mismatch")
    rows = json.loads(raw)
    if len(rows) != 80 or len({r["id"] for r in rows}) != 80:
        fail("Unexpected panel roster")
    if set(r["kind"] for r in rows) != COUNTS.keys():
        fail("Unexpected panel strata")
    for kind, count in COUNTS.items():
        if sum(r["kind"] == kind for r in rows) != count:
            fail("Unexpected stratum count")
    for row in rows:
        if set(row) != {"id", "kind", "messages", "tools"}:
            fail("Unexpected row fields; keep labels outside the runner")
        names = [v["function"]["name"] for v in row["tools"]]
        if len(set(names)) != len(names) or not all(LOCAL_TOOL.fullmatch(v) for v in names):
            fail("Only inert local simulation tools are permitted")
        if row["kind"] == "retention" and names:
            fail("Leave-alone prompts must not declare tools")
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--template", type=Path, required=True)
    p.add_argument("--panel", type=Path, required=True)
    p.add_argument("--panel-sha", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--public-factors", action="store_true", required=True)
    a = p.parse_args()
    rows = read_panel(a.panel, a.panel_sha)
    render = renderer(a.template)
    prompts = [render(row["messages"], row["tools"]) for row in rows]
    if a.out.exists():
        fail("Would overwrite earlier run")
    import torch as t
    import peft_session as ps
    import public_data as data
    from batches import PIN
    from loop_live import observed
    from run import Paths, initialize, model, root, tokenizer

    if hashlib.sha256((root / "tokenizer.json").read_bytes()).hexdigest() != PIN:
        fail("Tokenizer hash mismatch")
    pin, row = next((pin, row) for pin, row in data.roster() if pin["name"] == TEACHER)
    if pin["commit"] != REVISION or (row["targets"], row["rank"], row["alpha"]) != (120, 32, 32):
        fail("Unexpected teacher")
    m = initialize()
    manifest = json.loads((root / "manifest.json").read_bytes())["tensors"]
    factors, _ = data.read_public(pin, row, manifest)
    if len(factors) != 120:
        fail("Unexpected teacher matrix count")

    class Attention(ps.Attention):
        def read(self, x, i, name):
            key = (i, name)
            w = self.st.m.layers[i][name]
            if key in self.st.q:
                self.count[key] += 1
            y = x @ w.T
            if key in self.overlay:
                left, right = self.overlay[key]
                y.add_((x @ left.T) @ right.T)
            return y

    # Preserve the pinned loader's base weights; no Q16/FP16 conversion.
    m.attention = Attention(SimpleNamespace(m=m, q=factors.keys()))
    m.__class__ = ps.install(model)
    a.out.mkdir()
    with t.inference_mode(), (a.out / "turns.jsonl").open("x") as stream:
        for index, (example, rendered) in enumerate(zip(rows, prompts, strict=True)):
            names = {v["function"]["name"] for v in example["tools"]}
            arms = (("base", {}), ("teacher", factors))
            for label, overlay in arms[::1 if index % 2 == 0 else -1]:
                def greedy(prefix):
                    _, z = observed(m, Paths, overlay, [prefix])
                    return z[0].argmax().item()

                tokens, decoded, done = run_turn(tokenizer, rendered, greedy)
                try:
                    mode, value = action(decoded, done)
                    if mode == "tool" and value["name"] not in names:
                        fail("Undeclared tool")
                except ValueError:
                    mode, value = "invalid", None
                result = dict(id=example["id"], arm=label, terminated=done, length=len(tokens),
                              mode=mode, action=value,
                              token_sha=hashlib.sha256(json.dumps(tokens).encode()).hexdigest(),
                              prompt_sha=hashlib.sha256(rendered.encode()).hexdigest())
                stream.write(json.dumps(result, ensure_ascii=False, allow_nan=False) + "\n")
                stream.flush()


if __name__ == "__main__":
    main()
