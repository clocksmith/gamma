"""No GPU. A deterministic dummy stream catches indexing and branch-selection errors."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
import torch

from model import BYTES, SHAPE, fixed, MODEL, MODES, RANKS, K, W, H, D
from chronology import packed, digest, order
from prepare import prepare
from replay import run
from train import train_jobs

torch.set_num_threads(1)
mixer,terminal,packet=map(Path,sys.argv[1:])
tensors=fixed(mixer.read_bytes(),terminal.read_bytes())
q=json.loads(packet.read_bytes())
if q['mode']!='plain':raise ValueError('use public plain layout')
rng=np.random.default_rng(3)
x=rng.normal(size=(3,SHAPE)).astype('<f4')
x[:,D*6:D*6+W*K]=.125
row=x.tobytes()
assert len(row)==3*BYTES
answers=[dict(hash=digest(v.tobytes()),reply=dict(scores=([2,0] if i!=2 else [0,2]),chosen='1' if i==2 else '0')) for i,v in enumerate(x)]
with TemporaryDirectory() as tmp:
    root=Path(tmp)
    out=root/'fake'
    out.mkdir()
    proof=dict(mode='plain',input=digest(packet.read_bytes()),local=dict(valid=True))
    (out/'audit.json').write_bytes(packed(proof))
    ix=order()
    with (out/'samples.f32').open('wb') as dst,(out/'events.jsonl').open('wb') as log:
        for n,i in enumerate([*range(480),*range(320,340)]):
            dst.write(row)
            log.write(packed(dict(event='fork',i=i,job=ix[i][1],repeat=n>=480,tag=digest(row),
                                  voted='00',answers=answers)))
            if n==319:log.write(packed(dict(event='checkpoint',count=320)))
    learn=root/'learn'
    prepare(out,packet,learn)
    assert (learn/'train.f32').stat().st_size==BYTES*640
    assert len(json.loads((learn/'training.json').read_bytes())['points'])==320
    stored=root/'trained'
    train_jobs(learn,tensors,stored)
    pin=digest((stored/'allow.json').read_bytes())
    assert len(list(stored.glob('*.bin')))==120
    for k in MODES:
        result=run(out,packet,stored,pin,tensors,k,2)
        assert len(result['answers'])==160
        assert all(len(v['scores'])==2 for v in result['answers'].values())
        assert result['first_changed']==sum(v['answer'][0]=='1' for v in result['answers'].values())
        assert result['times_ns']['repeats']['n']==20
    print('Dummy trace passed feedback separation, 120 fits, 320 paired inferences and 40 repeats')
