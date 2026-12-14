"""Archive only anonymous score keys already committed by the public draw.

Regenerate via python score_keys.py home.csv. Without the argument, replay the
unchanged judge over the input-label digest, without any model or network.
"""
import json,sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import draw
import judge


def keys(raw):
    data,meta=draw.load(raw)
    judge.ck(meta==judge.read('PANEL.json'),'public draw')
    return [[i,j,g] for i,j,_,g in data['assess']]


def offline():
    panel=judge.read('PANEL.json')
    store=judge.read('labels.json')
    judge.ck(draw.report(store)==panel['splits']['assess']['labels'],'public scoring digest')
    data={'assess':[(i,j,None,g) for i,j,g in store]}
    def load(unused):
        return data,panel
    with TemporaryDirectory() as d,patch.object(draw,'load',load):
        src=Path(d)
        for name in ('eligibility.json','PANEL.json','trace.jsonl','runs'):
            (src/name).symlink_to(Path(name).resolve())
        (src/'calibration-score.json').symlink_to(Path('../phase_head/verdict.json').resolve())
        v=judge.judge(src,None)
    judge.ck(v==judge.read('verdict.json'),'every score and comparison')
    print('Reproduced scoring from the locked public label digest.')


if __name__=='__main__':
    if len(sys.argv)==2:
        print(json.dumps(keys(sys.argv[1]),separators=(',',':')))
    else:
        offline()
