"""Fetch the pinned upstream data, retaining only in-scope train and validation utterances.

Larson et al. (2019), CLINC150, CC BY 3.0. See SOURCE.md for provenance.
"""
import json,hashlib,subprocess
from pathlib import Path

REV='828f8093932c8fe6ca7936c3d2e52903b1c523de'
SHA='36923c3705a59e08fe9c3883d8bc2dd966ef93e22cb78ac41171782a698d56e0'
URL=f'https://raw.githubusercontent.com/clinc/oos-eval/{REV}/data/data_full.json'

def fetch(dest):
    data=subprocess.check_output(['curl','--fail','--silent','--show-error','--location',URL])
    if hashlib.sha256(data).hexdigest()!=SHA:raise ValueError('source changed')
    corpus=json.loads(data)
    dest.mkdir(exist_ok=True)
    for name,n in [('train',15000),('val',3000)]:
        rows=corpus[name]
        if len(rows)!=n:raise ValueError(name)
        with (dest/(name+'.json')).open('x') as f:
            f.write(json.dumps(rows,ensure_ascii=False,indent=None))

if __name__=='__main__':
    import sys
    fetch(Path(sys.argv[1]))
