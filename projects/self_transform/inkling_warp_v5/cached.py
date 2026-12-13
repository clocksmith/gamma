from pathlib import Path
read=lambda s:Path(s).read_text()
c=read('combine.mjs')
s=c[:c.index('const {fit,dev:queries}')].replace("read('combine.mjs')","read('cached.mjs')")
s+="const {fit}=JSON.parse(read('inputs.json'));\nconst tok=m=>Array.from(session.advanced.tokenizePrompt(m,{useChatTemplate:true}));\n"
s+=c[c.index('const jointSystem='):c.index('const prior=')]+'const emitted=[];\n'
s+=c[c.index('async function answer'):c.index('async function staged')]
s+=c[c.index('let ctx=null;'):].replace("if(session.supportsGenerationContext){","""const t=tick();
 log({type:'support',scoped:session.supports('generationContext')});
 session.require('generationContext');
 {""").replace("log({type:'cache',requested:true", "log({type:'cache',prepareMs:tick()-t,requested:true").replace('assert.deepEqual(await hashes(),before);','')
Path('cached.mjs').write_text(s)
Path('cached.sh').write_text(read('alternative.sh').replace('alias|combine','cached'))
