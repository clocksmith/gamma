"""One prompt, eight answers, eight rewards, at most one optimizer step."""
import argparse
import ast
import fcntl
import hashlib
import json
import random
import re
import time
from pathlib import Path

import torch

from grader import entry_names, grade


def advantages(rewards):
    centered = rewards - rewards.mean()
    std = rewards.std(unbiased=False)
    return centered / std.clamp_min(1e-8)


def grpo_loss(logp, old_logp, base_logp, advantage, beta, clip=0.2):
    ratio = (logp - old_logp.detach()).exp()
    direct = ratio * advantage
    clipped = ratio.clamp(1 - clip, 1 + clip) * advantage
    delta = base_logp.detach() - logp
    kl = torch.expm1(delta) - delta
    return (-torch.minimum(direct, clipped) + beta * kl).mean(), kl.mean()


def completion_logp(model, tokens, start, temperature=1.0):
    out = model(input_ids=tokens, use_cache=False, logits_to_keep=tokens.size(1) - start + 1)
    scores = out.logits[:, :-1].float() / temperature
    return scores.log_softmax(-1).gather(-1, tokens[:, start:, None]).flatten()


def sample(model, tokenizer, prompt, count, temperature, cap, device):
    text = tokenizer.apply_chat_template(
        [{"role": "user", "content": prompt}], tokenize=False,
        add_generation_prompt=True, enable_thinking=False)
    prefix = tokenizer(text, return_tensors="pt", add_special_tokens=False).input_ids.to(device)
    attention = torch.ones_like(prefix)
    with torch.no_grad():
        for _ in range(count):
            settings = dict(do_sample=bool(temperature), top_p=1.0, top_k=0,
                            temperature=temperature or 1.0, max_new_tokens=cap)
            tokens = model.generate(prefix, attention_mask=attention,
                                    pad_token_id=tokenizer.eos_token_id, **settings)
            start = prefix.size(1)
            answer = tokenizer.decode(tokens[0, start:], skip_special_tokens=True)
            yield tokens, start, answer


def code_only(answer):
    fenced = re.fullmatch(r"\s*" + "\x60" * 3 + r"(?:python|py)?[ \t]*\r?\n(.*?)"
                          + "\x60" * 3 + r"\s*", answer, re.S | re.I)
    return fenced[1] if fenced else answer.strip()


def mbpp(row):
    names = entry_names(row["code"])
    # A function name is part of the task interface, not a labeled solution.
    return ("Write Python code only. Implement: " + row["prompt"]
            + "\nRequired function names: " + ", ".join(names),
            names, "\n".join(row["test_list"]), "\n".join(row["test_imports"] or []))


def humaneval(row):
    name = row["entry_point"]
    module = ast.parse(row["prompt"])
    module.body = [node for node in module.body if getattr(node, "name", None) != name]
    helpers = ast.unparse(module)
    return ("Write a complete Python implementation for this function. Return only code:\n"
            + row["prompt"], [name], row["test"] + "\ncheck(" + name + ")\n", helpers)


def update(model, opt, draws, rewards, arm, beta):
    if arm == "base":
        return None, 0
    chosen = list(range(len(draws))) if arm == "grpo" else [i for i, r in enumerate(rewards) if r]
    if not chosen:
        return None, 0
    device = draws[0][0].device
    a = advantages(torch.tensor(rewards, device=device, dtype=torch.float32))
    opt.zero_grad(set_to_none=True)
    kl_values = []
    for i in chosen:
        tokens, start, _ = draws[i]
        if arm == "grpo":
            with torch.no_grad():
                old = completion_logp(model, tokens, start, 0.8)
                with model.disable_adapter():
                    ref = completion_logp(model, tokens, start, 0.8)
            loss, kl = grpo_loss(completion_logp(model, tokens, start, 0.8), old, ref, a[i], beta)
            kl_values.append(float(kl.detach()))
        else:
            loss = -completion_logp(model, tokens, start).mean()
        (loss / len(chosen)).backward()
    opt.step()
    return sum(kl_values) / len(kl_values) if kl_values else None, 1


def verify_data(path):
    sums = dict(reversed(line.split()) for line in
                Path(__file__).with_name("DATA.sha256").read_text().splitlines())
    if hashlib.sha256(path.read_bytes()).hexdigest() != sums[path.name]:
        raise RuntimeError(f"dataset hash mismatch: {path.name}")


def read_verified(root, names):
    import pyarrow.parquet as pq
    rows = {}
    for name in names:
        path = root / name
        verify_data(path)
        rows[name] = pq.read_table(path).to_pylist()
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--arm", choices=["base", "grpo", "sft"], required=True)
    parser.add_argument("--seed", type=int, choices=[17, 29, 43], required=True)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    if args.smoke and (args.arm, args.seed) != ("grpo", 17):
        parser.error("the frozen smoke is GRPO, seed 17")
    lock_path = "/run/media/x/models/doe-gpu-timing.lock"
    with open(lock_path, "rb") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.exit(75, "Jupiter GPU timing lock is held; no run started.\n")
        run(args)


def run(args):
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForImageTextToText, AutoTokenizer

    started = time.monotonic()
    here = Path(__file__).parent
    protocol_hash = hashlib.sha256((here / "PROTOCOL.md").read_bytes()).hexdigest()
    if protocol_hash != (here / "PROTOCOL.sha256").read_text().split()[0]:
        raise RuntimeError("protocol hash mismatch")
    if not torch.version.hip or not torch.cuda.is_available():
        raise RuntimeError("ROCm GPU is required; CPU fallback is disabled")
    seed = args.seed
    probe = torch.ones((2, 2), device="cuda")
    if not torch.equal((probe @ probe).cpu(), torch.full((2, 2), 2.0)):
        raise RuntimeError("ROCm matrix multiply probe failed")
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    rng = random.Random(seed)
    train_rows = read_verified(args.data, ["mbpp.parquet"])["mbpp.parquet"]
    heldout = args.data / "humaneval.parquet"
    verify_data(heldout)
    revision = (here / "MODEL.revision").read_text().strip()
    model_id = "Qwen/Qwen3.5-0.8B"
    tokenizer = AutoTokenizer.from_pretrained(model_id, revision=revision, local_files_only=True)
    model = AutoModelForImageTextToText.from_pretrained(
        model_id, revision=revision, local_files_only=True, dtype=torch.bfloat16).to("cuda")
    if args.arm != "base":
        model = get_peft_model(model, LoraConfig(r=8, lora_alpha=16,
                               lora_dropout=0.0, target_modules=["q_proj", "v_proj"]))
        opt = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad),
                                lr=2e-5, weight_decay=0)
    else:
        opt = None
    # eval() disables dropout; it does not disable autograd.
    model.eval()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", buffering=1) as log:
        def emit(**record):
            print(json.dumps(record), file=log)
        emit(kind="identity", arm=args.arm, seed=seed, smoke=args.smoke,
             torch=torch.__version__, hip=torch.version.hip, gpu=torch.cuda.get_device_name(0),
             protocol=protocol_hash, revision=revision)
        train = train_rows
        order = rng.sample(range(len(train)), 10 if args.smoke else 120)
        if args.arm != "base":
            for step, idx in enumerate(order, 1):
                row = train[idx]
                prompt, names, tests, setup = mbpp(row)
                draws = list(sample(model, tokenizer, prompt, 8, 0.8, 256, "cuda"))
                reasons = [grade(code_only(answer), names, tests, setup) for _, _, answer in draws]
                rewards = [int(reason == "pass") for reason in reasons]
                kl, updates = update(model, opt, draws, rewards, args.arm, 0.02)
                emit(kind="train", step=step, task=row["task_id"], reward=sum(rewards) / 8,
                     kl=kl, optimizer_steps=updates, reasons=reasons,
                     tokens=[t.size(1) - start for t, start, _ in draws])
        if args.smoke:
            emit(kind="complete", seconds=time.monotonic() - started)
            return
        # Reset eval sampling independently of the training RNG consumption.
        torch.manual_seed(seed + 10000)
        for row in read_verified(args.data, ["humaneval.parquet"])["humaneval.parquet"]:
            prompt, names, tests, setup = humaneval(row)
            measures = {}
            for key, count, temp in [("pass1", 1, 0), ("pass8", 8, 0.8)]:
                lengths, reasons, kls = [], [], []
                for tokens, start, answer in sample(model, tokenizer, prompt, count, temp, 256, "cuda"):
                    lengths.append(tokens.size(1) - start)
                    reasons.append(grade(code_only(answer), names, tests, setup, public_setup=setup))
                    if args.arm != "base":
                        with torch.no_grad():
                            lp = completion_logp(model, tokens, start, temp or 1.0)
                            with model.disable_adapter():
                                delta = completion_logp(model, tokens, start, temp or 1.0) - lp
                            kls.append(float((torch.expm1(delta) - delta).mean()))
                measures[key] = dict(pass_=int("pass" in reasons), reasons=reasons, tokens=lengths,
                                     kl=sum(kls) / len(kls) if kls else 0)
            emit(kind="eval", task=row["task_id"], **measures)
        emit(kind="complete", seconds=time.monotonic() - started)


if __name__ == "__main__":
    main()
