"""Make CL02 from the pinned operator with minimal, checked substitutions."""
from pathlib import Path
def patch(src,dest,pairs):
    s=Path(src).read_text()
    for before,after,n in pairs:
        assert s.count(before)==n,(src,before,s.count(before))
        s=s.replace(before,after)
    Path(dest).write_text(s)
patch('lift.mjs','two.mjs',[
 ('CL01','CL02',3),
 ('   y=ok(y+rnd(g*sine[(x>>6)&255],4096));',
  '   x=ok(x-rnd(g*sine[(y>>6)&255],4096));\n   y=ok(y+rnd(g*sine[(x>>6)&255],4096));',1),
 (' y=ok(y-rnd(g*sine[(x>>6)&255],4096));',
  ' y=ok(y-rnd(g*sine[(x>>6)&255],4096));\n x=ok(x+rnd(g*sine[(y>>6)&255],4096));',1)])
patch('fit.mjs','fit_two.mjs',[('./lift.mjs','./two.mjs',1)])
patch('compile.mjs','compile_two.mjs',[
 ('./lift.mjs','./two.mjs',1),('./fit.mjs','./fit_two.mjs',1),
 ('arm of modes',"arm of ['sine']",1),("const id=arm+sign","const id='two'+sign",1),
 ("'dense.bin'","'dense_check.bin'",1),("'programs.json'","'two.json'",1)])
