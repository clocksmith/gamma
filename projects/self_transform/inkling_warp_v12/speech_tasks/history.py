"""Reconcile the declared first job with the existing factual record before new training."""
from pathlib import Path
import hashlib,json
import audit_rank as a

BASE=Path(__file__).resolve().parent.parent/'generation'


def check():
    d=BASE/'functions-run'
    old=a.read(BASE/'audit.json')['counts']
    origin=a.read(d/'base.json')['facts']
    first,full=a.probes(origin)
    assert first==full==set(range(16))-{2} and origin['raw_sha']==a.PROBE
    out={}
    for name in ['base','rank4','q2','sibling']:
        raw=a.read(d/(name+'.json'))
        binary,wide=a.probes(raw['facts'])
        packet=None
        if name!='base':
            data=(d/(name+'.bin')).read_bytes()
            packet=dict(sha256=hashlib.sha256(data).hexdigest(),bytes=len(data))
        fields=old[name]
        assert len(binary)==fields['facts'] and len(first-binary)==len(fields['lost'])
        out[name]=dict(packet=packet,correct=len(fields['correct']),n=8,retained_binary=len(binary),
                       retained_greedy=len(wide),lost_binary=sorted(first-binary),lost_greedy=sorted(full-wide),
                       passes=(len(fields['correct'])>=4 and len(fields['correct'])>len(old['base']['correct'])
                               and not first-binary))
    assert not out['rank4']['passes'] and out['q2']['passes'] and out['sibling']['passes']
    return dict(was_registered='rank4',eligible=out['rank4']['passes'],arms=out)


if __name__=='__main__':print(json.dumps(check(),indent=1,sort_keys=True))
