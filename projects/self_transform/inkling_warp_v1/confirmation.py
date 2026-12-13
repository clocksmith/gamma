"""Reuse the frozen loader, fitting-free packet decoder and native LoRA path."""

from pathlib import Path
import hashlib


def script(path):
    return Path(path + ".mjs").read_text()


walk = script("walk")
assert (
    hashlib.sha256(walk.encode()).hexdigest()
    == Path("WALK.sha256").read_text().split()[0]
)
gen = script("generate")
s = walk[: walk.index("const prompts=Object.fromEntries")]
s += gen[
    gen.index("async function lora(") : gen.index("const prompts=Object.fromEntries")
]
s += """
const fresh=read('fresh/prompts.jsonl').toString().trim().split('\\n').map(JSON.parse);
assert.equal(fresh.length,56);assert.equal(new Set(fresh.map(p=>p.id)).size,56);
assert(fresh.every(p=>p.expected===undefined&&p.messages.length===2));
const prompts=Object.fromEntries(tasks.map(t=>[t,fresh.filter(p=>p.task===t||p.task==='retention')]));
const choices=JSON.parse(read('fresh/choices.json'));
"""
s += walk[walk.index("const existing=") : walk.index("const selections = [];")]
s = s.replace("hash(read('walk.mjs'))", "hash(read('confirm.mjs'))")
s += """
for(const r of existing){
 if(r.type==='open')assert.equal(r.source,hash(read('confirm.mjs')));
 if(r.type==='sites')assert.deepEqual(r.baseline,baseline);
}
for(const task of tasks){
 const choice=choices[task];
 assert(prompts[task].length===32);
 for(const arm of ['base','lora','trajectory']){
  const left=prompts[task].filter(p=>!done(task,arm,p));
  if(!left.length)continue;
  guard();await session.resetGenerationState();
  if(arm==='lora')await lora(task);
  if(arm==='trajectory'){
   assert(!session.activeLoRA);
   const p=Buffer.from(choice.packet,'hex');
   const refreshed=await fit(unpack(p));
   assert.deepEqual(refreshed.positions,choice.positions);
   const actual=await install(refreshed,grid[p[4]]);
   assert.deepEqual(actual,choice.gridRows[choice.idx].hashes);
   log({type:'rebuild',task,actual});
  }
  for(const p of left){
   const r=await gen(p);
   log({type:'answer',task,id:p.id,arm,...r});
  }
  await session.resetGenerationState();
  if(arm==='lora')await session.unloadLoRA();
  assert(!session.activeLoRA);
  if(arm==='trajectory'){
   assert.deepEqual(await install(null,0),baseline);
   log({type:'restored',task,baseline});
  }
 }
}
for(const l of layers)keyBuffers[l].destroy();
guard();log({type:'done',engine:check()});
}finally{await session?.close();await gpu.close()}
"""
Path("confirm.mjs").write_text(s)
