"""Only the fixed earlier replay can qualify a candidate."""
import hashlib
import json
from pathlib import Path
import sys


def eligibility(location):
    p=Path(location).read_bytes()
    a=json.loads(p)
    valid=(a.get('development_only') is True and a.get('qualifies') is True and
           set(a['gates'])=={'gap','smaller_4bit','neighborhood','native','retention'} and
           all(v is True for v in a['gates'].values()) and a['meta']['chosen'] in ('phase','triple') and
           a['meta']['same_batches']==46 and len(a['methods'])==34)
    return {'pass':valid,'arm':a['meta']['chosen'],'score':hashlib.sha256(p).hexdigest()}


if __name__=='__main__':
    r=eligibility(sys.argv[1])
    print(json.dumps(r,sort_keys=True,indent=1))
    sys.exit(0 if r['pass'] else 1)
