"""Tabulate all 65536 input bit patterns with the same pinned converter."""
from pathlib import Path
s=Path("projected.mjs").read_text().replace("hash(read('projected.mjs'))","hash(read('table.mjs'))")
i=s.index("  let arr=in16;")
j=s.index("  assert.equal(arr.byteLength",i)
s=s[:i]+"""  assert.equal(w.dtype,"f16");
  const arr=new Uint16Array(in16.length);
  for(let i=0;i<in16.length;i++)arr[i]=table[in16[i]];
"""+s[j:]
s=s.replace("const startup=new Map();","""const table=new Uint16Array(65536), f=new Float32Array(1), u=new Uint32Array(f.buffer);
for(let i=0;i<table.length;i++){u[0]=i<<16;table[i]=float32ToFloat16(f[0]);}
const startup=new Map();""")
Path('table.mjs').write_text(s)
