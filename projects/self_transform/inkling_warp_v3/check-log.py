"""Check preserved interrupted prefixes, including partially unwound stacks."""
from pathlib import Path
import json

raw = Path('result.jsonl').read_bytes()
log = [json.loads(r) for r in raw.splitlines()]
offsets = [i for i, r in enumerate(log) if r['type'] == 'open']
assert offsets[0] == 0
segments = sorted(Path('interrupted').glob('*.jsonl'), key=lambda f: f.stat().st_size)
assert len(segments) == len(offsets) - 1
for path, n in zip(segments, offsets[1:]):
    assert path.read_bytes() == b''.join(raw.splitlines(keepends=True)[:n])
for r in log:
    if r['type'] == 'setup':
        base = r['base']
    if r['type'] != 'move':
        continue
    if r['path'] == 'cold-on':
        applied = r['hashes']
        factors = dict(zip([23, 22], r['factors'], strict=True))
    assert r['factors'] == [factors[l] for l in r['order']]
    expected = applied if r['sign'] == 1 else base
    if r['path'] == 'cold-off' and r['order'] == [22]:
        expected = [base[0], applied[1]]
    assert r['hashes'] == expected
print('All archived prefixes and recorded intermediate transitions verified.')
