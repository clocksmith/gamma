"""Draw fresh bin questions with the #3 author's own generator, in its held-out wording, and split them into requests and a key.

usage: make.py SEED SETS REQUESTS.jsonl KEY.json PUBLIC.jsonl...
halo_state/ holds the author's generator.py, machine.py and readout.py byte for byte (see UPSTREAM.md). A set is six questions, one
for each depth. Ids gain the prefix `fresh-`, since the author's public ids use the same numbers. Requests carry only what the model is sent; the key carries the answer and the program that gives it. No drawn question
may repeat a public one word for word. The seed stays private until the answers are locked. Every draw reuses the same ids, so a key from
another draw would grade without an error. draw.json, written beside the key, pairs this draw's requests and key by hash. Publish it
before the run. If any of the three files exists, nothing is written.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

from halo_state.generator import generate
from halo_state.machine import run


def draw(seed, sets):
    rows = generate('heldout', sets, seed)
    for r in rows:
        if str(run(r['program']['start'], r['program']['operations'])[r['query']]) != r['expected']:
            raise ValueError('answer ' + r['item_id'])
    return rows


if __name__ == '__main__':
    seed, sets = int(sys.argv[1]), int(sys.argv[2])
    outputs = Path(sys.argv[3]), Path(sys.argv[4]), Path(sys.argv[4]).with_name('draw.json')
    if len(set(outputs)) < 3 or any(p.exists() for p in outputs):
        raise FileExistsError('an output exists, so a draw would be lost: use a new folder')
    rows = draw(seed, sets)
    public = {json.loads(x)['messages'][1]['content'] for p in sys.argv[5:] for x in Path(p).read_text().splitlines()}
    same = [r['item_id'] for r in rows if r['messages'][1]['content'] in public]
    if same:
        raise ValueError(f'{len(same)} questions repeat public ones')
    Path(sys.argv[3]).write_text(''.join(json.dumps(dict(id='fresh-' + r['item_id'], set=r['set_id'], depth=r['depth'], messages=r['messages'])) + '\n'
                                         for r in rows))
    Path(sys.argv[4]).write_text(json.dumps({'fresh-' + r['item_id']: dict(expected=r['expected'], depth=r['depth'], set=r['set_id'], query=r['query'],
                                                                program=r['program']) for r in rows}, indent=1))
    pair = dict(requests=sha256(Path(sys.argv[3]).read_bytes()).hexdigest(), key=sha256(Path(sys.argv[4]).read_bytes()).hexdigest())
    with outputs[2].open('x') as file:
        file.write(json.dumps(pair, indent=1) + '\n')
    print(len(rows), 'questions in', sets, 'sets; none repeats any of', len(public), 'public ones')
