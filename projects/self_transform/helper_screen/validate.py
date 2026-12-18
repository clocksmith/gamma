"""Mechanical checks on an authored job file. Needs the private Inkling tokenizer; reads no model."""
import json
from pathlib import Path
import re
import sys

from tokenizers import Tokenizer

from common import instruction

TOKENIZER = 'b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'
SYSTEM = '<|message_system|><|content_text|>Thinking effort level: 0<|end_message|>'


def problems(data, tokenizer, jobs=20, items=12):
    found = []
    if len(data.get('jobs', [])) != jobs:
        found.append(f'need {jobs} jobs')
    seen = set()
    for job in data.get('jobs', []):
        name = job.get('id', '?')
        if set(job) != {'id', 'title', 'rule', 'options', 'items'} or name in seen:
            found.append(f'{name}: fields or repeated id')
            continue
        seen.add(name)
        options = job['options']
        if not 5 <= len(options) <= 8 or len(set(options)) != len(options):
            found.append(f'{name}: needs 5 to 8 distinct options')
        if not (all(re.fullmatch(r'[0-9]{1,2}', o) for o in options)
                or all(re.fullmatch(r'[A-Za-z]{1,8}', o) for o in options)):
            found.append(f'{name}: options must be all whole numbers 0 to 99 or all single words of up to 8 letters')
        if len(job['rule']) > 220:
            found.append(f'{name}: rule has {len(job["rule"])} characters, limit 220')
        parts = [tokenizer.encode(' ' + o, add_special_tokens=False).ids for o in options]
        shared = 0
        while all(len(p) > shared + 1 for p in parts) and len({p[shared] for p in parts}) == 1:
            shared += 1
        first = [p[shared] for p in parts]
        if len(set(first)) != len(first):
            clash = sorted({o for o, t in zip(options, first) if first.count(t) > 1})
            found.append(f'{name}: these options cannot be told apart by the reader, rename them: {clash}')
        if len(job['items']) != items:
            found.append(f'{name}: need {items} items')
        counts = {o: 0 for o in options}
        for n, item in enumerate(job['items'], 1):
            if set(item) != {'text', 'answer'} or item['answer'] not in counts:
                found.append(f'{name} item {n}: fields or answer outside the options')
                continue
            counts[item['answer']] += 1
            text = item['text']
            for s in (job['rule'], text):
                if not re.fullmatch(r'[ -~]+', s) or '<|' in s or '|>' in s:
                    found.append(f'{name} item {n}: printable ASCII only')
            if len(text) > 110:
                found.append(f'{name} item {n}: item has {len(text)} characters, limit 110')
            row = dict(options=options, rule=job['rule'], item=text)
            prompt = (SYSTEM + '<|message_user|><|content_text|>' + instruction(row)
                      + '<|end_message|><|message_model|><|content_text|>Answer:')
            size = len(tokenizer.encode(prompt, add_special_tokens=False).ids) + shared
            if size > 128:
                found.append(f'{name} item {n}: prompt is {size} tokens, limit 128; shorten the rule or item')
        if min(counts.values()) < 1 or max(counts.values()) > 3:
            found.append(f'{name}: every option must be the answer 1 to 3 times, got {counts}')
    return found


if __name__ == '__main__':
    from hashlib import sha256
    raw = Path(sys.argv[2]).read_bytes()
    if sha256(raw).hexdigest() != TOKENIZER:
        sys.exit('wrong tokenizer file')
    report = problems(json.loads(Path(sys.argv[1]).read_text()), Tokenizer.from_str(raw.decode()))
    print('\n'.join(report) if report else 'OK')
    sys.exit(1 if report else 0)
