"""How many tokens each question reads afresh, and how long its database's tables are. No model.

usage: count.py STEP COUNTS.json      from a folder that holds quick.py. MODEL is the checkpoint folder. STEP holds requests.jsonl, both.jsonl and one.jsonl
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from tokenizers import Tokenizer

import quick

MARK, RULES = '\n\nQuestion: ', '\n\nThe result must have this form:\n'
tok = Tokenizer.from_file(str(Path(os.environ['MODEL'])/'tokenizer.json'))
size = lambda r, upto=None: len(tok.encode(quick.text(r, '0', ()) if upto is None else quick.text(r, '0', ()).rsplit(upto, 1)[0], add_special_tokens=False).ids)
half, out = Path(sys.argv[1]), {}
plain, looked, near = ({r['id']: r for r in map(json.loads, (half/name).read_text().splitlines())} for name in ('requests.jsonl', 'both.jsonl', 'one.jsonl'))
for i, r in plain.items():
    tables = r['messages'][-1]['content'].rsplit(MARK, 1)[0]
    before, whole = size(r, MARK), size(r)
    form = size(looked[i], '\n\nSolved questions on other databases') - size(looked[i], RULES)  # the five sentences, which no prompt is charged for
    out[i] = dict(database=sha256(tables.encode()).hexdigest()[:12], tables=before, lora=whole - before, fixed=whole - before, fast=size(looked[i]) - before - form, one=size(near[i]) - before - form)
Path(sys.argv[2]).write_text(json.dumps(out, indent=0) + '\n')
print(len(out), 'questions,', len({x['database'] for x in out.values()}), 'databases; read afresh by the LoRA', sum(x['lora'] for x in out.values()), 'by one', sum(x['one'] for x in out.values()), 'and by fast', sum(x['fast'] for x in out.values()))
