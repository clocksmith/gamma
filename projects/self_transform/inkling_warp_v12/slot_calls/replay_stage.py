"""Assemble just the code required for a replay in an empty, isolated directory."""
from pathlib import Path
import sys,hashlib,json
from slot_data import load,need,pin

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent.parent


def compose(where,inputs):
    where.mkdir(mode=0o700)
    hashes = {}
    def save(name,raw,expected=None):
        key = hashlib.sha256(raw).hexdigest()
        if expected is not None:need(key==expected,'checksum '+name)
        path = where/name
        need(path.resolve().is_relative_to(where.resolve()),'path')
        path.parent.mkdir(exist_ok=True)
        with path.open('xb') as out:out.write(raw)
        hashes[name] = key
    refs = json.loads((HERE/'replay-sources.json').read_bytes())
    for name,(rel,h) in refs.items():
        source = STUDY/rel
        need(source.resolve().is_relative_to(STUDY),'source')
        save(name,source.read_bytes(),h)
    frozen = {}
    for lock in ('LOCK.sha256','FIT.sha256'):
        for line in (HERE/lock).read_text().splitlines():
            value,name = line.split()
            frozen[name] = value
    source = load(inputs,HERE/'input-proof.json')
    need(pin(source)==json.loads((HERE/'schedule.json').read_text())['inputs'],'inputs')
    save('slot_calls/slot-inputs.json',inputs.read_bytes())
    save('policies-verdict.json',(HERE/'../workflows/policies-verdict.json').read_bytes(),
         frozen['policies-verdict.json'])
    # The only metadata needed by capture_calls.load are cap, tokenizer and input digest.
    proof = (HERE/'input-proof.json').read_bytes()
    save('slot_calls/slot-layout.json',proof,frozen['slot_calls/input-proof.json'])
    for name in ('slot_data.py','capture_calls.py','call_schedule.py','rank_factors.py',
                 'fit_calls.py','schedule.json','input-proof.json','veto.json'):
        save('slot_calls/'+name,(HERE/name).read_bytes(),frozen['slot_calls/'+name])
    for name in ('collect.sh','rank.sh'):
        raw = (HERE/name).read_bytes()
        need(hashlib.sha256(raw).hexdigest()==frozen['slot_calls/'+name],'launcher')
        lines = raw.splitlines(keepends=True)
        # The original hash chain included unrelated benchmark data and previous run products.
        select = [i for i,z in enumerate(lines) if z.startswith(b'for file in LOCK ')]
        need(len(select)==1 and b'sha256sum' in lines[select[0]],'launcher checks')
        lines[select[0]] = b'sha256sum -c --quiet REPLAY.sha256\n'
        save('slot_calls/'+name,b''.join(lines))
    (where/'REPLAY.sha256').write_text(''.join(hashes[k]+'  '+k+'\n' for k in sorted(hashes)))


if __name__=='__main__':
    compose(*map(Path,sys.argv[1:]))
