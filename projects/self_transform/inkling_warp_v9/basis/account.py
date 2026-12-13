"""Size diagnostic only. No packet, direction fitting or model call."""
import os,json,math
from tokenizers import Tokenizer
from pathlib import Path
tok=Tokenizer.from_file(str(Path(os.environ['MODEL'])/'tokenizer.json'))
src=json.load(open('cases.json'))
out={}
for name in ['missing','time']:
    cases=[v for v in src if v['t']==name and v['part']=='fit']
    assert len(cases)==8
    def ids(r):
        p=f"<|message_system|><|content_text|>{r['system']}<|end_message|><|message_system|><|content_text|>Thinking effort level: 0<|end_message|><|message_user|><|content_text|>{r['text']}<|end_message|><|message_model|><|content_text|>"
        return tok.encode(p).ids
    seq=list(map(ids,cases))
    assert all(len(r)<256 and max(r)<2**18 for r in seq)
    def common(xs):
        return next((i for i,g in enumerate(zip(*xs)) if len(set(g))>1),min(map(len,xs)))
    prefix=common(seq)
    suffix=common([s[prefix:][::-1] for s in seq])
    middle=[s[prefix:len(s)-suffix] for s in seq]
    pairtotals=[]
    for a,b in zip(middle[::2],middle[1::2]):
        l=common([a,b])
        r=common([a[l:][::-1],b[l:][::-1]])
        pairtotals.append(len(a)+len(b)-l-r)
    tokens=prefix+suffix+sum(pairtotals)
    # Global prefix + suffix lengths, four quadruples of lengths and label bitset.
    out[name]=dict(prompt_lengths=list(map(len,seq)),prefix=prefix,suffix=suffix,
                   paired_middle=pairtotals,token_ids=tokens,answer_bits=8,
                   bytes_before_decoder_header_coefficients_and_model_binding=math.ceil(tokens*18/8)+2+4*4+1)
print(json.dumps(out,indent=2))
