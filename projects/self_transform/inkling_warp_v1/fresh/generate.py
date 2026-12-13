"""Build the frozen holdout with Python 3.9+ and no third-party dependencies."""
import hashlib
import json
from pathlib import Path
from random import Random
import re

ROOT = Path(__file__).resolve().parent
SEED = 307413067
TASKS = ("strict-range-string", "tensor-byte-range")
SYSTEM = ('Reply only with the JSON string "bytes=START-END". '
          'START = offset. END = offset + storedBytes - 1.')
DTYPES = {"float16": 2, "float32": 4, "bfloat16": 2, "int8": 1}
LAYERS = ("attention.query", "attention.key", "attention.value",
          "attention.output", "mlp.up", "mlp.down", "mlp.gate", "adapter.proj")
SIZES = ((32, 64), (96, 128), (128, 128), (256, 64), (192, 256), (128, 384),
         (256, 512), (384, 192), (512, 64), (256, 768), (640, 128), (384, 384))
PROSE = (
    'In shard {shard}, tensor {name} starts at byte offset {offset}. '
    'It stores {storedBytes} bytes of {dtype} data in {rows} rows and {cols} columns. '
    'Which HTTP range fetches it?',
    'Read {name} from shard {shard}. This {rows} by {cols} matrix uses {dtype}. '
    'Its stored length is {storedBytes} bytes and its byte offset is {offset}. '
    'Give the HTTP range.',
    'Shard {shard} contains {name}, a {dtype} tensor with {rows} rows and {cols} columns. '
    'Fetch its {storedBytes} bytes starting at offset {offset}. What range do you need?',
    'What HTTP range covers tensor {name} in shard {shard}? '
    'The byte offset is {offset} and the stored size is {storedBytes} bytes. '
    'Its shape is {rows} by {cols} and its type is {dtype}.',
)


def estimate(s):
    # Approximate code-style tokenization, allowing extra pieces for long words.
    return sum((len(t) + 3) // 4 for t in re.findall(r'[A-Za-z]+|[0-9]{1,3}|[^\w\s]|_', s))


def record(task, index, system, user, answer):
    messages = [dict(role='system', content=system), dict(role='user', content=user)]
    assert sum(estimate(m["content"]) for m in messages) + 14 <= 145
    return dict(id=f"{task}-{index + 1:02}", task=task, messages=messages,
                expected=str(answer))


def build():
    rng = Random(SEED)
    # Balance both tasks by shape and dtype, independently permuting attributes.
    pairs = []
    for task in TASKS:
        dims = list(SIZES) * 2
        types = list(DTYPES) * 6
        rng.shuffle(dims)
        rng.shuffle(types)
        pairs.append(list(zip(dims, types)))
    intervals = []
    cases = []
    names = set()
    cursor = 0
    for i in range(24):
        order = [0, 1]
        rng.shuffle(order)
        for k in order:
            (rows, cols), dtype = pairs[k][i]
            nbytes = rows * cols * DTYPES[dtype]
            start = cursor + 64 * rng.randint(2, 1600)
            # Force a decimal boundary crossing on a subset of both tasks.
            if i % 4 == 0:
                boundary = (start // 100000 + 1) * 100000
                start = max(start, ((boundary - nbytes // 3) // 64) * 64)
            end = start + nbytes - 1
            assert start % 64 == 0 and end >= start
            if i % 4 == 0:
                assert start // 100000 < end // 100000
            intervals.append((start, end))
            cursor = end + 1
            layer = rng.choice(LAYERS)
            name = f'block.{i * 2 + k}.{layer}.weight'
            names.add(name)
            meta = dict(name=name, shard=f'part-{rng.randint(1, 12):02}',
                        offset=start, storedBytes=nbytes, dtype=dtype, shape=[rows, cols])
            if k == 0:
                user = 'HTTP range?\n' + json.dumps(meta, separators=(',', ':'))
            else:
                user = PROSE[i % len(PROSE)].format(rows=rows, cols=cols, **meta)
            cases.append(record(TASKS[k], i, SYSTEM, user, f'bytes={start}-{end}'))
    assert len(names) == len(intervals) == 48
    assert all(a[1] < b[0] for a, b in zip(intervals, intervals[1:]))
    arithmetic = [
        ('How many pencils are in 17 packs of 8?', 17 * 8),
        ('Subtract 86 from 243.', 243 - 86),
        ('Divide 432 by 12.', 432 // 12),
        ('Find the sum of 348 and 175.', 348 + 175),
        ('A hall has 24 rows of 15 seats each. How many seats are there?', 24 * 15),
        ('A jar held 190 beads. If 73 are removed, how many remain?', 190 - 73),
        ('Split 315 cards equally among 9 players. How many cards does each player get?', 315 // 9),
        ('A shop sold 67 tickets in the morning and 58 in the afternoon. How many in total?', 67 + 58),
    ]
    for i, (question, answer) in enumerate(arithmetic):
        cases.append(record('retention', i, 'Reply with only the integer answer.', question, answer))
    assert len({c["id"] for c in cases}) == len(cases) == 56
    return sorted(cases, key=lambda c: c['id'])


def main():
    cases = build()
    prompts = [{k: v for k, v in c.items() if k != "expected"} for c in cases]
    outputs = {
        'cases.json': json.dumps(cases, indent=2) + '\n',
        'prompts.jsonl': ''.join(json.dumps(p, separators=(',', ':')) + '\n' for p in prompts),
    }
    hashes = []
    for name in ['generate.py', *outputs]:
        path = ROOT / name
        data = outputs[name].encode() if name in outputs else path.read_bytes()
        if not path.exists():
            path.write_bytes(data)
        assert path.read_bytes() == data
        hashes.append(f'{hashlib.sha256(data).hexdigest()}  {name}\n')
        path.chmod(0o444)
    manifest = ROOT / 'SHA256SUMS'
    data = ''.join(hashes).encode()
    if not manifest.exists():
        manifest.write_bytes(data)
    assert manifest.read_bytes() == data
    manifest.chmod(0o444)


if __name__ == '__main__':
    main()
