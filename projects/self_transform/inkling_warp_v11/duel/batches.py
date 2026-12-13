"""Identical raw prompt framing to both frozen development evaluations."""
from pathlib import Path
import json,hashlib

GROUPS=('solo-S2','binding-S2','solo-S4','binding-S4','binding-S1')
SITES=(17,23)
ARMS=('svd_lora','plain_lora')
WEIGHT='self_attn.o_proj.linear.weight'
PIN='b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'

def message(prompt,text):
    return (f"<|message_system|><|content_text|>{prompt} Reply YES or NO.<|end_message|>"
            "<|message_system|><|content_text|>Thinking effort level: 0<|end_message|>"
            f"<|message_user|><|content_text|>Case: {text}\nAnswer:<|end_message|><|message_model|><|content_text|>")

def batch(panel,split,tokenizer):
    rows=panel[split]
    limit=360 if split=='fit' else 820
    seqs=[tokenizer.encode(message(panel['rule'],r['text'])).ids for r in rows]
    if max(map(len,seqs))>512:raise ValueError('unexpected context')
    start=0
    while start<len(rows):
        end=start
        nodes=set()
        for stop in range(start+2,len(rows)+1,2):
            paths={tuple(ids[:i]) for ids in seqs[stop-2:stop] for i in range(1,len(ids)+1)}
            if len(nodes|paths)>limit:break
            nodes.update(paths)
            end=stop
        if start==end:raise ValueError('one pair exceeds capacity')
        yield rows[start:end],seqs[start:end],len(nodes)
        start=end

def budget(data,tokenizer):
    if tuple(data)!=GROUPS:raise ValueError('unrecognized roster')
    summary={}
    for g,p in data.items():
        summary[g]={}
        for split,count in [('fit',48),('val',32)]:
            if len(p[split])!=count:raise ValueError('bad split')
            h=hashlib.sha256()
            packets=[]
            for rows,seqs,size in batch(p,split,tokenizer):
                h.update(json.dumps(seqs,separators=(',',':')).encode())
                packets.append(dict(nodes=size,n=len(rows),tokens=sum(map(len,seqs)),longest=max(map(len,seqs))))
            summary[g][split]=dict(blocks=packets,sha=h.hexdigest())
    return summary

if __name__=='__main__':
    import sys
    from tokenizers import Tokenizer
    path=Path(sys.argv[1])
    if hashlib.sha256(path.read_bytes()).hexdigest()!=PIN:raise ValueError('tokenizer changed')
    print(json.dumps(budget(json.loads(Path('panels.json').read_text()),Tokenizer.from_file(str(path))),indent=2))
