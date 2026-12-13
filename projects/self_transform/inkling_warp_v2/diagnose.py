"""Factorial development probes. No access to the v2 scored outcomes."""
from pathlib import Path
import json, hashlib
V=Path('../inkling_warp_v1')
b=(V/'confirm.mjs').read_bytes()
assert hashlib.sha256(b).hexdigest() == '3b0c53e14a2917b0959f5a3cf9b8741a706321187664fcbd1d7f15295f115b55'
s=b.decode()
s=s[:s.index('const fresh=')] + s[s.index('try{\n const access'):s.index('for(const r of existing)')]
s=s.replace("read('confirm.mjs')","read('diagnose.mjs')").replace('maxSeqLen=512','maxSeqLen=768').replace('maxSeqLen,512','maxSeqLen,768')
s=s.replace('async function fit(rows)',"async function fit(rows,keep=true)").replace('for (const j of pos) {','for (const j of pos) { if(!keep && j===pos[2])continue;')
s=s.replace('  competitors = Array.from', '''  if(retentionProbe){
    const row=2*V;
    assert.deepEqual(Array.from(targets),[68383,198,1]);
    margin={quote:logits[row+1],end:logits[row+200010],diff:logits[row+1]-logits[row+200010]};
  }
  competitors = Array.from''')
s+=Path('diagnose.inc.js').read_text()
s+=b.decode()[b.decode().index('for(const l of layers)keyBuffers[l].destroy()'):]
Path('diagnose.mjs').write_text(s)
# Pair metadata, size and number of digits. 32,768 B shapes. Force carry
# across 100,000 with offset +80,000, avoid it with offset +16,000.
system=json.loads((V/'first/strict-range-string/train.jsonl').read_text().splitlines()[0])['messages'][0]['content']
old=json.loads((V/'fresh/cases.json').read_text())
reword=next(r['messages'][0]['content'] for r in old if r['task']=='strict-range-string')
records=[]
for i in range(2):
    for carry in [0,1]:
        meta=dict(name=f'model.layers.{8+9*i}.self_attn.relative_position_bias.proj',shard=19+i,
                  offset=28700000+9000000*i+16000+64000*carry,storedBytes=32768,dtype='BF16',shape=[16,1024])
        assert (meta['offset']//100000 != (meta['offset']+32767)//100000)==bool(carry)
        prose=('In shard {shard}, tensor {name} starts at byte offset {offset}. '
               'It stores {storedBytes} bytes of {dtype} data in 16 rows and 1024 columns. '
               'Which HTTP range fetches it?').format(**meta)
        for a,sys in enumerate([system,reword]):
            for u,text in enumerate([json.dumps(meta,separators=(',',':')),prose]):
                records.append(dict(id=f'{i}{carry}{a}{u}',messages=[dict(role='system',content=sys),dict(role='user',content=text)]))
r=next(x for x in old if x['id']=='retention-03')
Path('diagnostic.json').write_text(json.dumps(dict(records=records,leak=dict(id=r['id'],messages=r['messages'])),indent=2)+'\n')
