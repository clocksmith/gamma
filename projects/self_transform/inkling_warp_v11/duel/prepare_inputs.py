"""Recompute eligibility, prompts, and the complete set of disclosed controls before a fit."""
from pathlib import Path
import panel,json,sys,tempfile,hashlib
from batches import GROUPS

def verify():
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)
        panel.write(p)
        assert panel.GROUPS==GROUPS
        for f in ('manifest.json','controls.jsonl','panels.json'):
            assert (p/f).read_bytes()==Path(f).read_bytes(),f
    assert len(GROUPS)==5
    assert all('S3' not in g for g in GROUPS)
    print('All and only five eligible development groups. Both original panel failures preserved.')
if __name__=='__main__':verify()
