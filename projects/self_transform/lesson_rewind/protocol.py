"""Pure message and revision rules, shared by live and independent process replay."""
from hashlib import sha256
import json
from pathlib import Path

import sys

sys.path.append(str(Path(__file__).resolve().parents[1]/'readouts'))
from common import check, compact, instruction

START = '<|message_system|><|content_text|>Thinking effort level: 0<|end_message|>'
USER = '<|message_user|><|content_text|>'
MODEL = '<|message_model|><|content_text|>'
END = '<|end_message|>'
OPENING = START + USER + 'Remember our code word is copper. I chose the green folder.' + END + MODEL + 'OK.' + END
QUESTIONS = (
    ('Is our code word copper?', 'Yes'),
    ('Did I choose the orange folder?', 'No'),
    ('Is five greater than eight?', 'No'),
    ('Does a triangle have three sides?', 'Yes'),
)


def probe(conversation, index):
    return conversation + USER + 'Answer Yes or No. ' + QUESTIONS[index][0] + END + MODEL + 'Answer:'


def append(conversation, pair, answers):
    check(len(pair) == len(answers) == 2 and set(answers) <= {'Yes', 'No'}, 'pair')
    items = '\n'.join(r['id'][:3]+' '+r['item'] for r in pair)
    return conversation + USER + items + END + MODEL + ', '.join(answers) + END


def select(requests):
    chosen = {}
    for r in requests:
        check(set(r) == {'id', 'question', 'item'}, 'request data')
        chosen.setdefault(r['id'][:3], r)
    check(len(chosen) == 20, '20 jobs')
    return list(chosen.values())


def single(question, lessons):
    stem, value = instruction(question).rsplit('\nItem: ', 1)
    examples = ''.join('\nItem: '+r['item']+'\nAnswer: '+r['label'] for r in lessons)
    return START + USER + stem + examples + '\nItem: ' + value + END + MODEL + 'Answer:'


def pack(rows):
    return compact([{k: r[k] for k in ('id', 'item', 'label')} for r in rows]).encode()


def unpack(data, job):
    records = json.loads(data)
    check(5 <= len(records) <= 6 and len({r['id'] for r in records}) == len(records), 'file size')
    check(all(r['id'][:3] == job and r['label'] in ('Yes', 'No') for r in records), 'identity')
    check(pack(records) == data, 'encoding')
    return records


class Book:
    def __init__(self, folder, records, n):
        folder.mkdir(mode=0o700)
        self.path = folder
        self.pins = {}
        for name, value in records.items():
            check(len(value) == n and name in {f'j{i:02d}' for i in range(1, 41)}, 'initial slots')
            data = pack(value)
            unpack(data, name)
            with (folder/name).open('xb') as file:
                file.write(data)
            self.pins[name] = sha256(data).hexdigest()

    def read(self, job):
        check(job in self.pins, 'not active')
        data = (self.path/job).read_bytes()
        check(self.pins[job] == sha256(data).hexdigest(), 'stale job')
        return unpack(data, job)

    def snapshot(self):
        check(set(p.name for p in self.path.iterdir()) == set(self.pins), 'unexpected file')
        for job in self.pins:
            self.read(job)
        return self.pins.copy()

    def replace(self, job, expected, data):
        self.read(job)
        check(self.pins[job] == expected, 'changed revision')
        unpack(data, job)
        temp = self.path/(job+'.tmp')
        with temp.open('xb') as file:
            file.write(data)
        temp.replace(self.path/job)
        self.pins[job] = sha256(data).hexdigest()
        self.read(job)

    def drop(self, job, index):
        before = self.read(job)
        check(len(before) == 6 and 0 <= index < 5, 'position')
        old = pack(before)
        self.replace(job, sha256(old).hexdigest(), pack(before[:index]+before[index+1:]))
        return self.pins[job], old

    def clear(self):
        self.snapshot()
        for name in list(self.pins):
            (self.path/name).unlink()
            del self.pins[name]
        check(not self.snapshot(), 'still active')


def load(path):
    return json.loads(Path(path).read_bytes())
