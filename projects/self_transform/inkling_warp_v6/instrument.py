from pathlib import Path
import hashlib
p=Path('node_modules/dopplerx/src/inference/pipelines/text/logits/index.js')
assert hashlib.sha256(p.read_bytes()).hexdigest()=='a76f4bb79927b6f98154b7e6cbe5f358bea469fbb470ece84990c08aff351353'
s=p.read_text()
t='    // A one-token final prefill chunk'
assert s.count(t)==1
p.write_text(s.replace(t,"    await globalThis.readProjection?.(device, matmulInputTensor, lmHeadGPU, lmHeadDtype, matmulRows, lmHeadBuffer.layout, hiddenSize);\n"+t))
print(hashlib.sha256(p.read_bytes()).hexdigest(),str(p))
