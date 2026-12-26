"""Turns the rows of verse.mjs --make into token IDs with the engine of the CPU tests: quick.prompt, effort 0.2, no example has a thought.

usage: prompts.py ROWS.jsonl READY.jsonl      from a folder that holds quick.py. MODEL is the checkpoint folder. No model is loaded
"""
import json
import os
from pathlib import Path
import sys

from tokenizers import Tokenizer

import quick
import think

tok = Tokenizer.from_file(str(Path(os.environ['MODEL'])/'tokenizer.json'))
one = tok.token_to_id
rows = [json.loads(x) for x in Path(sys.argv[1]).read_text().splitlines()]
with open(sys.argv[2], 'x') as f:
    print(json.dumps(dict(stop=one(quick.STOP), after=one(think.TEXT), end=one(think.END))), file=f)
    for r in rows:
        ids = quick.prompt(tok, dict(id=r['id'], messages=[dict(role='user', content=r['ask'])]), '0.2', 4096, 700, r['shown'])
        print(json.dumps(dict(arm=r['arm'], id=r['id'], ids=ids + ([] if r['arm'] == 'thought' else [one(think.TEXT)]))), file=f)  # without a thought, the answer is opened
print(len(rows), 'prompts, longest', max(len(json.loads(x)['ids']) for x in Path(sys.argv[2]).read_text().splitlines()[1:]))
