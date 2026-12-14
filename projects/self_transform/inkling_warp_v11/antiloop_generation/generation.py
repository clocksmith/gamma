"""Pinned official rendering and full greedy turns, with no tool execution."""
import hashlib
import json
from pathlib import Path

from jinja2.sandbox import ImmutableSandboxedEnvironment

TEMPLATE_SHA = "53a9035f3255945704b5857657cfb00c1165090c0641c4f782a0cbf268cc16dc"
ASSISTANT = "<|message_model|>"
THINK = "<|content_thinking|>"
TEXT = "<|content_text|>"
TOOL = "<|content_invoke_tool_json|>"
END = "<|end_message|>"
DONE = "<|content_model_end_sampling|>"
TOKENS = 512


def fail(message):
    raise ValueError(message)


def renderer(path):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != TEMPLATE_SHA:
        fail("Official Jinja template hash mismatch")
    # Transformers' generation blocks track loss masks, not rendered bytes.
    source = raw.decode().replace("{%- generation -%}", "").replace("{%- endgeneration -%}", "")
    env = ImmutableSandboxedEnvironment()
    env.filters["tojson"] = lambda obj, **kw: json.dumps(obj, ensure_ascii=False, **kw)
    env.globals["raise_exception"] = fail
    template = env.from_string(source)

    def render(messages, tools):
        history = template.render(messages=messages, tools=tools, reasoning_effort="none",
                                  add_generation_prompt=True)
        if history.endswith(ASSISTANT):
            fail("Pinned template unexpectedly emitted its own generation prefix")
        return history + ASSISTANT

    return render


def run_turn(tokenizer, rendered, next_token, max_tokens=TOKENS):
    """next_token receives the actual prefix; it must return full-vocabulary argmax."""
    if not 1 <= max_tokens <= TOKENS:
        fail("Invalid turn budget")
    prefix = tokenizer.encode(rendered, add_special_tokens=False).ids
    stop = tokenizer.encode(DONE, add_special_tokens=False).ids
    if len(stop) != 1:
        fail("Unexpected end-of-sampling encoding")
    generated = []
    for _ in range(max_tokens):
        token = int(next_token(prefix + generated))
        generated.append(token)
        if token == stop[0]:
            return generated, tokenizer.decode(generated, skip_special_tokens=False), True
    return generated, tokenizer.decode(generated, skip_special_tokens=False), False


def action(text, terminated):
    """Return the visible reply or one declared tool proposal; never call a tool."""
    if not terminated or not text.endswith(DONE):
        fail("Turn did not terminate")
    body = text[:-len(DONE)]
    if body.startswith(THINK):
        _, sep, body = body[len(THINK):].partition(END)
        if not sep:
            fail("Unclosed thinking span")
        body = body.removeprefix(ASSISTANT)
    if not body.endswith(END):
        fail("Incomplete action")
    body = body[:-len(END)]
    if END in body or THINK in body or ASSISTANT in body or DONE in body:
        fail("Unexpected extra segment")
    if body.startswith(TEXT) and body[len(TEXT):].strip() and TOOL not in body:
        return "text", body[len(TEXT):]
    name, sep, payload = body.partition(TOOL)
    if sep and name:
        obj = json.loads(payload)
        if isinstance(obj, dict) and obj.keys() == {"name", "args"}:
            if obj["name"] == name and isinstance(obj["args"], dict):
                return "tool", obj
    fail("Invalid action")
