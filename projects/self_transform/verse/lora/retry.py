"""PLAN.md's `retry`: stock Inkling writes at once, the marker says what is wrong, and it tries again, up to three more times. It sees no thought and no LoRA.

usage: retry.py OUT REQUESTS.jsonl VERSE.mjs      on Jupiter, from the folder that holds round 2's engine. MODEL is the checkpoint folder and CMU the dictionary
       retry.py --test                            the loop on a stand-in, with no model
"""
import json
from pathlib import Path
import subprocess
import sys

LEVEL, WINDOW, ANSWER, TRIES, LANES = '0.2', 2048, 400, 4, 12


def lines(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines()]


def told(fault):
    """The marker's words as a person would say them."""
    kind, _, what = fault.partition(': ')
    if kind == 'rhyme':
        return 'The words "{}" and "{}" have to rhyme, and they don\'t.'.format(*what.split(' and '))
    return {'syllables': f'The syllables are wrong: {what}.', 'word': f'The word that must be used is missing: {what}.', 'same': 'Two lines end in the same word.', 'form': f'It has {what}. That is the wrong number.',
            'unknown': f'"{what}" at the end of a line is not in the dictionary. End the line in a common word.', 'cut': 'It ran on and never stopped. Write the poem only, and stop after it.'}[kind]


def again(ask, answer, fault):
    answer = answer.replace('<|', '< |')  # a reply that ran on may hold the format's own marks
    return f'{ask}\n\nYou wrote this:\n\n{answer.strip()}\n\nIt isn\'t right yet. {told(fault)} Write the poem again and keep every rule above. Reply with the poem only.'


def loop(asks, serve, mark, out):
    """serve(rows, folder) writes folder/answers.jsonl. A poem that the marker accepts isn't asked again."""
    now, last, spent = dict(asks), {}, dict.fromkeys(asks, 0)
    for n in range(1, TRIES + 1):
        folder = out/f'try-{n}'
        folder.mkdir(mode=0o700)
        serve([dict(id=i, messages=[dict(role='user', content=x)]) for i, x in now.items()], folder)
        said, wrong = {r['id']: r for r in lines(folder/'answers.jsonl')}, mark(folder/'answers.jsonl')
        if set(said) != set(now) or set(wrong) != set(now):
            raise ValueError('a reply is missing')
        for i, r in said.items():
            last[i] = dict(r, tries=n, fault=wrong[i])
            spent[i] += r['steps']
        now = {i: again(asks[i], said[i]['answer'], wrong[i]) for i in now if wrong[i]}
        print('try', n, 'right so far', len(asks) - len(now), 'of', len(asks), flush=True)
        if not now:
            break
    (out/'answers.jsonl').write_text(''.join(json.dumps(dict(last[i], steps=spent[i])) + '\n' for i in asks))


def execute(out, requests, verse):
    import os
    import time

    from tokenizers import Tokenizer
    import torch
    import cpu
    import generate
    import passes
    import quick
    import shared
    import think
    from common import check, sha, write
    from cost import marks
    from inkling import TOKENIZER

    root, out = Path(os.environ['MODEL']), Path(out)
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT, quick.STOP)]
    with torch.inference_mode():
        cpu.guard(60)
        check(torch.get_num_threads() == 6, 'worker configuration')
        data, modules = [sha(x) for x in (requests, verse)], quick.engine()
        generate.WINDOW, generate.ANSWER = WINDOW, ANSWER
        model = passes.Folded(root)
        start, parity = quick.every(model.layers), shared.qualify(model, tok, lines('practice_hard.jsonl')[:2])
        out.mkdir(mode=0o700)

        def serve(rows, folder):
            for n in range(0, len(rows), LANES):
                generate.serve(model, tok, [(r['id'], quick.prompt(tok, r, LEVEL, WINDOW, ANSWER)) for r in rows[n:n + LANES]], marks(special, '0'), folder)

        loop({r['id']: r['messages'][0]['content'] for r in lines(requests)}, serve, lambda path: json.loads(subprocess.run(['node', verse, '--mark', path], check=True, capture_output=True, text=True).stdout), out)
        check(quick.every(model.layers) == start and data == [sha(x) for x in (requests, verse)] and modules.items() <= quick.engine().items(), 'a file or a weight changed during the run')
        write(out/'receipt.json', dict(model=cpu.PIN, level=LEVEL, window=WINDOW, answer_cap=ANSWER, tries=TRIES, data=data[0], marker=data[1], weights=start, modules=modules, parity=parity, answers=sha(out/'answers.jsonl'), cpu_seconds=time.process_time()))


def test():
    import tempfile
    asked = []

    def serve(rows, folder):
        asked.append({r['id']: r['messages'][0]['content'] for r in rows})
        (folder/'answers.jsonl').write_text(''.join(json.dumps(dict(id=r['id'], answer=f"poem {len(asked)}", steps=10)) + '\n' for r in rows))
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder)
        loop(dict(a='write a', b='write b', c='write c'), serve, lambda path: {r['id']: None if r['id'] == 'a' or r['id'] == 'b' and len(asked) == 3 else 'rhyme: corner and morning' for r in lines(path)}, out)
        got = {r['id']: r for r in lines(out/'answers.jsonl')}
    assert [sorted(x) for x in asked] == [['a', 'b', 'c'], ['b', 'c'], ['b', 'c'], ['c']]
    assert {i: (r['tries'], r['steps'], r['fault'] is None) for i, r in got.items()} == dict(a=(1, 10, True), b=(3, 30, True), c=(4, 40, False))
    assert asked[1]['b'].startswith('write b\n\nYou wrote this:\n\npoem 1\n\n') and '"corner" and "morning" have to rhyme' in asked[1]['b'] and 'poem 2' in asked[2]['b'] and 'poem 1' not in asked[2]['b']
    assert '<|' not in again('write', 'a <|end_message|> b', 'same: two lines end in one word')
    for fault in ('syllables: line 1 has 6', 'word: no "bread"', 'same: two lines end in one word', 'form: 30 lines', 'unknown: unscarred', 'cut: the answer has no end'):
        assert told(fault).endswith('.')
    print('the loop is ok')


if __name__ == '__main__':
    test() if sys.argv[1] == '--test' else execute(*sys.argv[1:])
