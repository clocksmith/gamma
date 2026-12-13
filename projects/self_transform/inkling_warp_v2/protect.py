from pathlib import Path
import json
s=Path('diagnose.mjs').read_text()
s=s[:s.index("const {records,leak}=")]+Path('protect.inc.js').read_text()+s[s.index('for(const l of layers)keyBuffers[l].destroy();'):]
s=s.replace("read('diagnose.mjs')","read('protect.mjs')").replace("normalized(keys[l].subarray(at * W, (at + 1) * W))","key(keys[l].subarray(at * W, (at + 1) * W),l)")
assert s.count('key(keys[l]')==1
Path('protect.mjs').write_text(s)
data=Path('../inkling_warp_v1/first/strict-range-string/evaluation.jsonl').read_text()
Path('retention.jsonl').write_text(''.join(l for l in data.splitlines(True) if json.loads(l)['suite']=='retention'))
