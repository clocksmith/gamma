"""Instrument only a private copy of Doppler for row access."""
import hashlib
from pathlib import Path
p=Path('node_modules/dopplerx/src/loader/model-executor.js')
assert hashlib.sha256(p.read_bytes()).hexdigest()=='94f97024083a1a1b87187525562b44702db546765c1d56b20b3cdc50a42dee69'
s=p.read_text()
match='    this.embeddings = await loadEmbeddings(ctx);'
assert s.count(match)==1
p.write_text(s.replace(match,match+'\n    globalThis.inputWeights = this.embeddings;'))
