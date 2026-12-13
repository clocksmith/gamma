from pathlib import Path
read=lambda s: Path(s).read_text()
src=read('combine.mjs').split("const {fit,dev:queries}")[0].replace("read('combine.mjs')","read('dispatch.mjs')")
swap=read('swap.inc')
src+=swap[swap.index("const E="):swap.index("const tokens=")]
swap="const started=tick();\n"+swap[swap.index("const body="):swap.index('for(const q of [...fit')]+swap[swap.index('async function dispatchRows'):]
src+=read('dispatch.inc').replace('// EMBEDDING',swap)
c=read('combine.inc')
src+=c[:c.index("const prior=")]+"const emitted=[];\n"
src+=c[c.index("async function answer"):c.index("async function staged")]
src+=c[c.index("let ctx=null;"):c.index(" log({type:'cache'")]
src+=" log({type:'cache',supported:!!ctx,tokens:globalThis.fixedDemoPrefix?.length});\n if(ctx)for(const q of requests)await answer('prompted',q,prompted(q),ctx);\n"
src+=c[c.index('}finally{ctx?.close()'):].replace('assert.deepEqual(await hashes(),before);','')
Path('dispatch.mjs').write_text(src)
Path('dispatch.sh').write_text(read('alternative.sh').replace('alias|combine','dispatch'))
