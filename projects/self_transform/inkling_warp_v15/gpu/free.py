"""Bind the audited GPU loader to the coding inputs without editing Doppler."""
from pathlib import Path
from hashlib import sha256
import subprocess
import sys


def write(name,source):
    file=root/name
    with file.open('x') as f:
        f.write(source)
    subprocess.run(['node','--check',file],check=True)
    print(sha256(file.read_bytes()).hexdigest(),file.name,sep='  ')


gpu=Path(__file__).resolve().parent
root=Path(sys.argv[1]).resolve()
assert root.name=='doppler' and not (root/'.git').exists()
for h,name in map(str.split,(gpu/'PAGED.sha256').read_text().splitlines()):
    assert sha256((root/name).read_bytes()).hexdigest()==h,name
base=(root/'paged.mjs').read_text()
bind=(gpu/'free.js.in').read_text()
start=base.index("const R=readFileSync('reports/")
pre=base[:start].replace("readFileSync,readdirSync,","readFileSync,readdirSync,writeFileSync,")
pre=pre.replace("['probe','trace'].includes(mode)","mode==='code'")
code=base[base.index('async function main()'):base.index('  const started=performance.now();')]
code=code.replace('st15_paged','st15_code').replace('Doppler_weather','dev-prompts.json').replace('weather_development','dev,retain')
code=code.replace('trace:json(ids)','study:"free"')
main=pre+'const clocks=()=>peers.map(id=>engineNs(id));\n'+code+bind+base[base.rindex("  await ready();log('complete'"):]
# Retain only compact outer choices for public development code, after readback.
pages=(root/'pages.mjs').read_text()
mark='trace.update(new Uint8Array(ids.buffer));'
assert pages.count(mark)==1 and main.count("'./pages.mjs'")==1
write('code-pages.mjs',pages.replace(mark,mark+'globalThis.study.record(ids);'))
write('code.mjs',main.replace("'./pages.mjs'","'./code-pages.mjs'"))
watch=(gpu/'page-guard.mjs').read_text().replace('^page','^device').replace("['probe','trace'].includes(mode)","(mode==='code')")
watch=watch.replace("minutes:25","minutes:99").replace("Math.floor(900-","Math.floor(5400-")
watch=watch.replace("'paged.mjs'","'code.mjs'")
write('code-guard.mjs',watch)
