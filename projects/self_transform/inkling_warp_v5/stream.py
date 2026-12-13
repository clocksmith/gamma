from pathlib import Path
read=lambda s: Path(s).read_text()
s=read('choose.mjs').split('const contracts=')[0].replace("read('choose.mjs')","read('stream.mjs')")
s+="assert.deepEqual(labels,['green','blue']);\n"
swap=read('swap.inc')
swap="const started=tick();\n"+swap[swap.index("const body="):swap.index('for(const q of [...fit')]+swap[swap.index('async function dispatchRows'):]
s+=read('stream.inc').replace('// EMBEDDING',swap)
Path('stream.mjs').write_text(s)
Path('stream.sh').write_text(read('choose.sh').replace('choose','stream'))
