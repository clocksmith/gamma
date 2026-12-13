"""Build deterministic synthetic range and retention cases."""
from pathlib import Path
import json
import math
import operator
import random

ROOT = Path(__file__).resolve().parent
RANGE_SYSTEM = 'Return the HTTP byte range header value as a JSON string to read exactly this tensor from its shard. Offsets start at zero and the last byte in a Range header is inclusive.'
RETENTION_SYSTEM = 'Reply with only the integer answer.'


def compact(value):
    return json.dumps(value, ensure_ascii=True, separators=(',', ':'))


def record(task, index, system, prompt, expected):
    return dict(id=f'{task}-{index:02d}', task=task, messages=[
        dict(role='system', content=system),
        dict(role='user', content=prompt),
    ], expected=expected)


def ranges(rng):
    shapes = [(256, 256), (128, 256), (256, 768), (768, 256),
              (512, 512), (128, 512), (512, 896), (1024, 512),
              (384, 384), (64, 384), (384, 1024), (1024, 384),
              (768, 128), (128, 768), (640, 640), (64, 640)]
    rng.shuffle(shapes)
    layers = rng.sample(range(36), len(shapes))
    offsets = [rng.randrange(10_000_000 + j * 5_500_000,
                             14_000_000 + j * 5_500_000, 32)
               for j in range(len(shapes))]
    rng.shuffle(offsets)
    for index, ((rows, cols), layer, start) in enumerate(zip(shapes, layers, offsets), 1):
        if rows == cols:
            module = rng.choice(['self_attn.q_proj', 'self_attn.o_proj'])
        elif rows > cols:
            module = rng.choice(['mlp.up_proj', 'mlp.gate_proj'])
        elif cols % rows == 0:
            module = rng.choice(['self_attn.k_proj', 'self_attn.v_proj'])
        else:
            module = 'mlp.down_proj'
        tensor = dict(name=f'model.layers.{layer}.{module}.weight',
                      shard=rng.randint(1, 8), offset=start,
                      storedBytes=2 * math.prod((rows, cols)),
                      dtype='BF16', shape=[rows, cols])
        end = start + tensor['storedBytes'] - 1
        yield record('range', index, RANGE_SYSTEM, compact(tensor), f'bytes={start}-{end}')


def retention(rng):
    ops = [('+', operator.add), ('-', operator.sub), ('*', operator.mul),
           ('/', operator.floordiv)] * 2
    rng.shuffle(ops)
    for index, (symbol, calculate) in enumerate(ops, 1):
        left, right = rng.randint(12, 49), rng.randint(3, 11)
        if symbol == '/':
            left *= right
        elif symbol in '+-':
            left += 30
            right += 12
        yield record('retention', index, RETENTION_SYSTEM,
                     f'{left} {symbol} {right} = ?', str(calculate(left, right)))


def main():
    rng = random.Random(0xD43C9E617A)
    cases = [*ranges(rng), *retention(rng)]
    prompts = [{k: v for k, v in item.items() if k != 'expected'} for item in cases]
    (ROOT / 'cases.json').write_text(json.dumps(cases, indent=2) + '\n', encoding='ascii')
    (ROOT / 'prompts.jsonl').write_text(''.join(compact(p) + '\n' for p in prompts),
                                      encoding='ascii')


if __name__ == '__main__':
    main()
