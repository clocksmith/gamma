from pathlib import Path
p=Path('node_modules/dopplerx/src/loader/inkling2-loop-loader.js')
s=p.read_text()
old='return requireWeight2D(val, loc.shape, name);'
assert s.count(old)==1
p.write_text(s.replace(old, 'const w = requireWeight2D(val, loc.shape, name); globalThis.captureWeight(name,w,getDevice()); return w;'))
