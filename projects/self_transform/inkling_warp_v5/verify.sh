#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c ANSWERS.sha256
python3 - <<'PY'
from pathlib import Path
import hashlib
def check(name,expected):
    p=Path(name)
    if not p.is_file(): p=Path('../inkling_warp_v4')/name
    assert hashlib.sha256(p.read_bytes()).hexdigest()==expected, name
import subprocess,sys,tempfile,shutil
with tempfile.TemporaryDirectory() as tmp:
    work=Path(tmp)/'rebuild'
    work.mkdir()
    (Path(tmp)/'inkling_warp_v4').symlink_to(Path('../inkling_warp_v4').resolve())
    for inc in Path('.').glob('*.inc'): shutil.copy(inc,work)
    subprocess.run([sys.executable,Path('prepare.py').resolve()],cwd=work,check=True)
    for rebuilt in [*work.glob('*.json'),*work.glob('*.mjs')]:
        assert rebuilt.read_bytes()==Path(rebuilt.name).read_bytes(),rebuilt.name
    for file in ['dispatch.py','cached.py','choose.py','stream.py','dispatch.sh','cached.sh','swap.inc','alternative.sh','generate.py']:
        shutil.copy(file,work)
    for script in ['dispatch.py','cached.py','choose.py','stream.py','generate.py']:
        subprocess.run([sys.executable,script],cwd=work,check=True)
    for name in ['dispatch.sh','dispatch.mjs','cached.sh','cached.mjs','choose.mjs','choose.sh','stream.sh','stream.mjs','gold.json','prompts.json']:
        assert Path(name).read_bytes()==(work/name).read_bytes(), name
for key in ['qualify','edit','alias','combine','dispatch','cached','choose','stream']:
    for line in Path(key+'.sha256').read_text().splitlines():
        digest, name = line.split()
        if name=='chat-models.json' or name.startswith('node_modules/'): continue
        check('prompts.json' if name=='new.json' else name,digest)
for line in Path('COMBINATION.md').read_text().splitlines():
    if line.startswith(('| generate.py ', '| prompts.json ', '| gold.json ')):
        _, name, digest, _ = map(str.strip,line.split('|'))
        check(name,digest)
PY
for entry in qualify edit alias combine dispatch cached choose stream; do node --check "$entry.mjs"; done
node test.mjs
python3 -m unittest -q
python3 rescore_iq03.py ../inkling_warp_v3 | cmp - iq03.json
python3 format_check.py | cmp - format.json
python3 extract.py q1.jsonl | cmp - answers.jsonl
python3 score.py cases.json answers.jsonl | cmp - qualification.json
python3 extract.py q1.jsonl edit1.jsonl | cmp - all.jsonl
python3 score.py cases.json all.jsonl | cmp - score.json
python3 validate.py | cmp - checks.json
python3 alias_score.py | cmp - alias.json
python3 evaluate_combo.py c2.jsonl | cmp - combo.json
python3 dispatch_score.py d1.jsonl | cmp - dispatch.json
python3 cached_score.py k2.jsonl | cmp - cached.json
python3 dispatch_score.py h1.jsonl --choice | cmp - choice.json
python3 postprocess.py | cmp - postprocess.json
python3 stream_score.py m1.jsonl | cmp - stream.json
python3 - <<'PY'
import hashlib,json,statistics
from pathlib import Path
from direct_cost import batch
d=json.loads(Path('direct.json').read_text())
assert len(d['block_mean_us'])==31 and min(d['block_mean_us'])>0
assert d['median_us']==statistics.median(d['block_mean_us'])
assert d['source']==hashlib.sha256(Path('direct_cost.py').read_bytes()).hexdigest()
assert d['answers']==batch()==[row['expected'] for row in json.loads(Path('gold.json').read_text())]
PY
