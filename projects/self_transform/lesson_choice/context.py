"""Create a plain prompt or inject only the chosen verified examples."""
from hashlib import sha256
import json
from pathlib import Path

from lessons import by_job, series, serialize, decode, routes
from common import check, clock, instruction


def message(row, examples):
    first = '<|message_system|><|content_text|>Thinking effort level: 0<|end_message|>'
    task = instruction(row)
    question, item = task.rsplit('\nItem: ', 1)
    check(item == row['item'], 'item')
    text = ''.join('\nItem: ' + x['item'] + '\nAnswer: ' + x['label'] for x in examples)
    user = '<|message_user|><|content_text|>' + question + text + '\nItem: ' + item + '<|end_message|>'
    return first + user + '<|message_model|><|content_text|>Answer:'


def get(root):
    return json.loads(Path(root).read_bytes())


def check_split(phase, feedback, future):
    seq = series(phase)
    jobs = by_job(seq)
    check(set(feedback) == set(jobs), 'jobs')
    for j in jobs:
        check([x['id'] for x in feedback[j]] == jobs[j][:6], 'lessons')
        check(all(set(x) == {'id', 'item', 'label', 'gap'} for x in feedback[j]), 'support fields')
    later = [i for i in seq if i in jobs[i[:3]][6:]]
    check([r['id'] for r in future] == later, 'future order')
    check(all(set(r) == {'id', 'question', 'item'} for r in future), 'request fields')


def requests(phase, support, future):
    check_split(phase, support, future)
    for i, row in enumerate(future):
        j = row['id'][:3]
        data = support[j]
        start = clock()
        names = routes(data, row, phase == 'evaluation')
        ready = clock()
        unique = list(dict.fromkeys(names.values()))
        # Balance order without using any labels from later requests.
        offset = i % len(unique)
        for k, key in enumerate(unique[offset:] + unique[:offset]):
            t = clock()
            packed = serialize(data, key)
            texts = decode(packed, j)
            prompt = message(row, texts)
            meta = dict(id=row['id'], lessons=key, retained_sha=sha256(packed).hexdigest(),
                        prompt_sha=sha256(prompt.encode()).hexdigest(), prompt_bytes=len(prompt.encode()))
            yield row, prompt, meta, ready-start if k == 0 else 0, clock()-t
