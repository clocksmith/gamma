"""Run only after the metadata for all 32 bursts is public. No model calls."""
from pathlib import Path
import sys,json
from tokenizers import Tokenizer
from audit_rank import pin,read,require
from functions_data import supports
from judge_phase import job
from slot_data import digest,TK

HERE=Path(__file__).resolve().parent


def grade(where,path):
    require(digest(path.read_bytes())==TK,'vocabulary')
    tok=Tokenizer.from_file(str(path))
    _,prompts,meta=supports(tok)
    require(meta==read(HERE/'../generation/functions.json'),'development input pin')
    receipts=HERE/'head-session'
    pins=read(receipts/'closing.json')['output']
    require(set(pins)=={p.stem for p in where.glob('*.private')}=={
        f'{j:02d}-{k}' for j in range(1,9) for k in 'MIFL'},'all bursts')
    scores={}
    charges={}
    data=prompts['base']
    keys=sorted(data,key=lambda k:(len(data[k]),k))
    seqs=[data[k] for k in keys]
    def encoded(obj):
        return len(json.dumps(obj,separators=(',',':'),sort_keys=True).encode())
    for key,value in pins.items():
        work=read(receipts/(key+'.json'))['work']
        sent=read(where/(key+'.private'))
        require(work['keys']==keys and pin(seqs)==work['inputs'],'prompt identity')
        require(pin(sent)==value,'emissions')
        scores[key]=job(sent,value,work,data,tok)
        # stream12.generate hashes the FP32 first logits and the two canonical sequences.
        charges[key]=[len(keys)*200058*4,encoded(seqs),encoded(sent)]
    return dict(answers=scores,generation_hash_bytes=charges)


if __name__=='__main__':
    print(json.dumps(grade(*map(Path,sys.argv[1:])),indent=1,sort_keys=True,allow_nan=False))
