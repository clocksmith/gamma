"""Reproduce the frozen auditor failure, then use the admitted two-byte reference.

No change to audit_bursts.py, its timing arithmetic, or the study decision.
The reference is from the previous session, independently pinned before this run.
"""
from hashlib import sha256
import json
import audit_bursts as frozen
from audit_phase import match, feature_check
from audit_rank import read, require, PROBE, ROOT, probes

HERE=frozen.ROOTDIR
ADMISSION='54f3f73987dca37c787800f5ec2d299c7b806d3948b2b25fc0b77ffc8928d67c'


def pinned(path,digest):
    require(sha256(path.read_bytes()).hexdigest()==digest,'pinned input '+str(path))
    return read(path)


def check(reference,start,end,old):
    require(old['sha']==PROBE and PROBE not in (start['sha'],start['raw_sha']),'wrong historical reference')
    require(match(reference,start) and match(reference,end),'two-byte reader logits')
    require(probes(old)==feature_check(reference)==feature_check(start)==feature_check(end)
            ==(set(range(16))-{2},)*2 and old['top']==reference['top'],'prior decisions')
    return {k:max(abs(a-b) for a,b in zip(old[k],reference[k],strict=True)) for k in ('yes','no')}


def baselines():
    contract=pinned(HERE/'admission.json',ADMISSION)
    key='phase-session/closing.json'
    earlier=pinned(HERE/'../phase_service'/key,contract['worker'][key])
    old=pinned(HERE/'../slot_calls/slot-ranks/opening.json',
               'c546e9f0f8ce39f4c5771b3eaad32323d06775264a48dcc2a52e74ecb3aa82ef')
    start=read(frozen.SESSION/'opening.json')
    end=read(frozen.SESSION/'closing.json')
    require(contract['checkpoint']==earlier['stamp']['full']==old['whole']
            ==start['scope']['full']==end['stamp']['full']==ROOT,'checkpoint pin')
    return earlier['final'],start['base'],end['final'],old['probes']


def recount():
    original=PROBE
    require(frozen.PROBE==original,'original check must run first')
    try:
        frozen.audit()
    except ValueError as exc:
        require(exc.args==('base',),'unexpected rejection')
    else:
        raise ValueError('original failure not reproduced')
    previous,start,end,old=baselines()
    differences=check(previous,start,end,old)
    # Substitute only the reader-specific reference, never the data being scored.
    frozen.PROBE=previous['raw_sha']
    try:
        result=frozen.audit()
    finally:
        frozen.PROBE=original
    result['baseline_check']=dict(original_auditor='rejected at base',rank_digest=original,
        admitted_reader=previous['raw_sha'],initial=start['raw_sha'],restored=end['raw_sha'],
        max_abs_difference_vs_rank=differences,prior_top_changes=0,post_run_correction=True)
    return result


if __name__=='__main__':
    print(json.dumps(recount(),indent=1,sort_keys=True,allow_nan=False))
