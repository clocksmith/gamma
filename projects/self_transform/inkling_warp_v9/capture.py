"""Cache exactly the receptive field of the final two four-tap convolutions."""
import os, json, time, sys, hashlib
from pathlib import Path
from tokenizers import Tokenizer
import torch as t
from tail_probe import library

t.set_grad_enabled(False)
assert t.get_num_threads()==6 and t.get_default_device().type=='cpu'
rows=json.loads(Path(sys.argv[1]).read_text())
dest=Path(sys.argv[2])
dest.mkdir(exist_ok=True)
root=Path(os.environ['MODEL'])
tok=Tokenizer.from_file(str(root/'tokenizer.json'))
Model,*_=library()
start=time.monotonic()
m=Model(root)
print('loaded',time.monotonic()-start,flush=True)
for r in rows:
    start=time.monotonic()
    prompt=f"<|message_system|><|content_text|>{r['system']}<|end_message|><|message_system|><|content_text|>Thinking effort level: 0<|end_message|><|message_user|><|content_text|>{r['text']}<|end_message|><|message_model|><|content_text|>"
    ids=tok.encode(prompt).ids
    assert 7 <= len(ids) <= 512
    path=dest/hashlib.sha256(prompt.encode()).hexdigest()
    if not path.exists():
        m.routes=[]
        m.hidden(ids)
        k,h,states=m.cut
        tape=t.cat([v[-7:].flatten() for v in (k,h,*states)])
        assert tape.numel()==408576//4 and t.isfinite(tape).all()
        tape.numpy().tofile(dest/'tmp')
        (dest/'tmp').rename(path)
    print(json.dumps(dict(id=r['id'],tokens=len(ids),file=path.name,sha=hashlib.sha256(path.read_bytes()).hexdigest(),seconds=time.monotonic()-start)),flush=True)
