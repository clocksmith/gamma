"""Reject a change in fitting behavior across the post-fit reader correction."""
import json
from hashlib import sha256
from grep_report import training
from recount import RAW


def audit():
    assert __debug__
    first='greptrain01'
    second='greptrain02'
    old=(RAW.parent/'grep_fit.py').read_text()
    assert old.replace("unpack('attention',blob,3)","unpack(blob,'attention',3)")==(
        RAW.parent/'grep_fit_v2.py').read_text()
    prior=list(map(json.loads,(RAW/(first+'.jsonl')).read_bytes().splitlines()))
    assert prior[-1]['event']=='restored' and prior[-1]['arm']=='training'
    assert (RAW/(first+'.status')).read_text().strip()=='1'
    steps,active,end=training(second)
    old_steps=[x for x in prior if x['event']=='update']
    assert len(steps)==len(old_steps)==18
    assert all(q[k]==r[k] for q,r in zip(steps,old_steps) for k in
               ['step','packet','original','arm','tokens','hits','loss','gradient'])
    b=(RAW/(first+'.bin')).read_bytes()
    assert b==(RAW/(second+'.bin')).read_bytes()
    print('# Replaying the Grep fit after fixing the reader\n')
    print('All 18 incoming packet hashes, target counts, losses, hit counts and gradient norms matched.')
    print(f"Final {len(b):,} B, SHA-256 {sha256(b).hexdigest()}.")
    print(f"\nFirst attempt, measured training steps only {sum(q['seconds'] for q in old_steps):.2f} s.")
    print(f"Second attempt, whole worker {end['seconds']:.2f} s, active facts {active['kept']}/15.")
    print('The first attempt ended before activating the packet. No active facts were observed in it.')


if __name__=='__main__':audit()
