"""How many tokens each question reads afresh, and how long its database's tables are. No model.

usage: count.py STEP COUNTS.json      from a folder that holds quick.py. MODEL is the checkpoint folder. STEP holds requests.jsonl, both.jsonl and one.jsonl
"""
import json
import os
from pathlib import Path
import sys

from tokenizers import Tokenizer

import quick

MARK, RULES = '\n\nQuestion: ', '\n\nThe result must have this form:\n'
tok = Tokenizer.from_file(str(Path(os.environ['MODEL'])/'tokenizer.json'))
size = lambda r, upto=None: len(tok.encode(quick.text(r, 'none', ()) if upto is None else quick.text(r, 'none', ()).rsplit(upto, 1)[0], add_special_tokens=False).ids)
half, out, order = Path(sys.argv[1]), {}, {}
plain, looked, near = ({r['id']: r for r in map(json.loads, (half/name).read_text().splitlines())} for name in ('requests.jsonl', 'both.jsonl', 'one.jsonl'))
for i, r in plain.items():
    tables = r['messages'][-1]['content'].rsplit(MARK, 1)[0]
    before, whole = size(r, MARK), size(r)
    form = size(looked[i], '\n\nSolved questions on other databases') - size(looked[i], RULES)  # the five sentences, which no prompt is charged for
    out[i] = dict(database=order.setdefault(tables, len(order)), tables=before, lora=whole - before, fixed=whole - before, fast=size(looked[i]) - before - form, one=size(near[i]) - before - form)
Path(sys.argv[2]).write_text(json.dumps(out, indent=0) + '\n')
print(len(out), 'questions,', len(order), 'databases; read afresh by the LoRA', sum(x['lora'] for x in out.values()), 'by one', sum(x['one'] for x in out.values()), 'and by fast', sum(x['fast'] for x in out.values()))
