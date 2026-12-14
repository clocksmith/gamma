"""Exact factor order for the pinned fourth PEFT release. Stable framing of existing coder."""
import json,struct,time
from pathlib import Path
import numpy as np
import torch
import codec as f
from codec import require,digest
from public_data import sites,read_public,roster,union
from provider import keys,label

INDICES=(1,2,6,9)
REGISTRY=roster(Path('../peft_check'))
SHAPES=union([REGISTRY[i-1] for i in INDICES])
require(list(SHAPES)==list(keys()) and len(SHAPES)==144,'site union')
PIN,ROW=REGISTRY[8]
DIMS=sites(ROW)
R=16
RAW=30867456
PARTS=np.array([n*R for h,w in DIMS.values() for n in (w,h)],'<u4')
require(int(PARTS.sum())*4==RAW and len(DIMS)==120 and ROW['rank']==R and
        ROW['alpha']==32 and ROW['payload_bytes']==RAW,'published dimensions')
CATALOG={label(k):dict(dtype='BF16',shape=list(s)) for k,s in SHAPES.items()}

def read_raw():
    meta=json.loads(Path('../peft_live/receipts/item-09.json').read_bytes())
    x,proof=read_public(PIN,ROW,CATALOG)
    require(proof['model']['sha256']==meta['files']['model']['sha256'] and meta['gain']==2.0 and
        proof['decoded_bytes']==RAW,'source check')
    raw=bytearray()
    for k,(h,w) in DIMS.items():
        a,b=x[k]
        require(tuple(a.shape)==(R,w) and tuple(b.shape)==(h,R),'factor shape')
        for v in (a,b):
            require(v.dtype==torch.float32,'representation')
            raw.extend(v.contiguous().numpy().astype('<f4',copy=False).tobytes())
    require(len(raw)==RAW,'complete')
    return bytes(raw),proof

def pack(data,body):
    require(len(data)==RAW and 0<len(body)<=RAW,'length')
    return f.HEADER.pack(b'TF02',9,7,RAW,len(body),digest(data))+body
def unpack(frame):
    require(len(frame)>=f.HEADER.size,'missing header')
    h=f.HEADER.unpack_from(frame)
    body=frame[f.HEADER.size:]
    require(h[:5]==(b'TF02',9,7,RAW,len(body)) and 0<len(body)<=RAW,'bad frame')
    raw=f.unpack_body(body,PARTS,4)
    require(len(raw)==RAW and digest(raw)==h[-1],'numerical identity')
    return raw
def encode_same():
    ref=json.loads(Path('../phase_fourth/fourth.json').read_bytes())['adapter']
    high=ref['records']['fields']['high'];low=ref['records']['fields']['low']
    raw,proof=read_raw()
    require(ref['input_sha']==digest(raw).hex(),'release changed')
    words=f.split(raw,4)
    a=f.channel(words[0],PARTS,*high)
    b=f.channel(words[1],PARTS,*low)
    body=f.FIELD.pack(*high,*low,len(a),len(b))+a+b
    frame=pack(raw,body)
    require(len(frame)==ref['framed'] and digest(frame).hex()==ref['body_sha'],'frame changed')
    return frame
