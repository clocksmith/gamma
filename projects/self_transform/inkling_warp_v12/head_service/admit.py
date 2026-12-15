"""Bind the predeclared prerequisites to the same worker, model and reader builds."""
import hashlib,json
from pathlib import Path
from audit_rank import read,require,ROOT

HOME=Path(__file__).resolve().parent.parent


def admit():
    gate=read(HOME/'slot_calls/audit.json')['decision']
    measured=read(HOME/'phase_service/audit.json')
    proof=measured['verification']
    require(gate['eligible'] is False,'rank pass takes priority')
    require(proof['exact'] and proof['oldest_equals_direct'] and
            proof['checkpoint']==ROOT and proof['changes']['n']==100,'phase prerequisites')
    files={}
    for prefix,folder,names in (
        ('','slot_calls',['slot-ranks/closing.json']),
        ('','call_gradients',['verdict.json']),
        ('','call_sites',['base.json','r4.json','r32.json']),
        ('iw12-fast-active/','integer_complex',['measured.json']),
        ('iw12-fast-active/','inactive_heads',['measured.json','native/run.sha256','native/verified.json']),
        ('live-projections/','integer_service',['amd-products.json']),
        ('live-projections/','two_byte',['real-amd.json','synthetic-amd.json']),
        ('','phase_service',['phase-session/closing.json','phase-events.jsonl'])):
        for name in names:
            local=HOME/folder/name
            worker=prefix+(folder+'/' if prefix or folder.startswith('call_') else '')+name
            require(worker not in files and local.stat().st_size>0,'missing or ambiguous pin')
            files[worker]=hashlib.sha256(local.read_bytes()).hexdigest()
    return dict(rank_eligible=gate['eligible'],phase_exact=proof['exact'],phase_bc_equal=proof['oldest_equals_direct'],
                phase_speed=measured['speed'],phase_behavior=measured['behavior'],checkpoint=ROOT,worker=files)


if __name__=='__main__':print(json.dumps(admit(),indent=1,sort_keys=True))
