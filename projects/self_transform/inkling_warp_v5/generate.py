"""Generate a deterministic paired byte-range evaluation set."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SPANS = (
    (41_120, 256),
    (98_976, 1_024),
    (342_784, 4_096),
    (987_232, 16_384),
    (2_451_024, 8_192),
    (6_978_944, 32_768),
)
# Each pair appears once in each half, with both sources interleaved.
ORDER = (
    (2, 'cedar'), (4, 'birch'), (1, 'birch'),
    (0, 'cedar'), (5, 'birch'), (3, 'cedar'),
    (1, 'cedar'), (2, 'birch'), (5, 'cedar'),
    (3, 'birch'), (0, 'birch'), (4, 'cedar'),
)


def opaque_id(name):
    return hashlib.sha256(f'gamma-ranges-v1/{name}'.encode('ascii')).hexdigest()[:20]


def main():
    prompts, gold = [], []
    for position, (index, source) in enumerate(ORDER):
        start, count = SPANS[index]
        keys = dict(id=opaque_id(f'row/{position}'), pair=opaque_id(f'pair/{index}'))
        record = dict(offset=start, storedBytes=count, source=source)
        prompts.append(dict(**keys, record=record))
        eligible = source == 'birch'
        expected = json.dumps(f'bytes={start}-{start + count - 1}') if eligible else 'NO'
        gold.append(dict(**keys, label='YES' if eligible else 'NO', expected=expected))

    for filename, rows in [('prompts.json', prompts), ('gold.json', gold)]:
        (ROOT / filename).write_bytes((json.dumps(rows, indent=2) + '\n').encode('utf-8'))


if __name__ == '__main__':
    main()
