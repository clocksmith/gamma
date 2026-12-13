"""Make a single holdout packet after the development gate. No answer input."""
from pathlib import Path
import hashlib,json
rows=[json.loads(r) for r in Path('dev.jsonl').read_text().splitlines()]
assert rows[-1]['type']=='done'
loss={r['kind']:r['mean'] for r in rows if r['type']=='nll'}
assert loss[1]<loss[-1]
moves=[r for r in rows if r['type']=='move' and r['label']=='single' and r['kind']==1]
assert [r['sign'] for r in moves]==[1,-1]
assert moves[1]['verifiedMs']<3000 and moves[1]['hashes']==next(r['base'] for r in rows if r['type']=='setup')
Path('lift.bin').write_bytes(bytes.fromhex(json.loads(Path('packets.json').read_text())[1]['hex']))
Path('lift.sha').write_text(hashlib.sha256(json.dumps(moves[0]['hashes'],separators=(',',':')).encode()).hexdigest()+'\n')
