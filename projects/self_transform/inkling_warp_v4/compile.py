"""Emit development packets from IQ03 fitting factors exclusively."""
import json
from pathlib import Path
import hashlib
log=[json.loads(l) for l in Path('profile2.jsonl').read_text().splitlines()]
assert log[-1]['type']=='done'
f=next(r['factors'] for r in log if r['type']=='move')
for l in [22,23]:
    assert hashlib.sha256(Path('profile1.jsonl.'+str(l)).read_bytes()).hexdigest()==f[23-l]
