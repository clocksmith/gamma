"""Marks reworded.py's round and pairs it with step 1, message by message. usage: paired.py AUTHOR KEY.json ANSWERS HASHES

ANSWERS holds step-1/once and step-1/lora-once, read before, and reworded/once: the arms short_shown, stock and lora on the 32 reworded messages. HASHES is ANSWERS.sha256, published before.
Added after the LoRA's first 32 answers were read. It decides nothing, and PLAN.md's rules stand as they were.
What it can show: if the LoRA gets many more of the reworded messages right than of the test's, the wording of a message matters to it. If short_shown gains as much, the reworded messages are easier for both.
What it can't show: low counts in both wordings don't show that the LoRA learned nothing. Only the LoRA is asked without the rules in both wordings, so a gap isn't shown to be the adapter's alone.
"""
import json
from pathlib import Path
import sys

from read import HERE, hashes, marked, need, sha

IDS = [f'desk-{i:03}' for i in range(32)]
TEST = dict(lora='step-1/lora-once', short_shown='step-1/once')
ASKED = dict(lora='requests.jsonl', stock='requests.jsonl', short_shown='short_shown.jsonl')


def main(author, key, answers, published):
    sys.path.insert(0, str(author))
    import desk
    made, pinned, first, table = hashes(HERE/'MADE.sha256'), hashes(published), [], {}
    need(sha(key) == made['key.json'] and sha(author/'desk.py') == made['author/desk.py'], 'another key or judge')
    key = json.loads(key.read_text())
    trained = [pinned[f'lora-train/trained/lora/{name}'] for name in ('adapter_model.safetensors', 'adapter_config.json')]

    def right(name, files, arm):
        run = answers/name
        receipt, rows = json.loads((run/arm/'receipt.json').read_text()), [json.loads(x) for x in (run/arm/'answers.jsonl').read_text().splitlines()]
        first.append(receipt)
        need(all(receipt[k] == first[0][k] for k in ('model', 'weights', 'modules', 'tokenizer')), f'{name}/{arm}: another model or runner')
        need(pinned.get(f'{name}/{arm}') == sha(run/arm/'answers.jsonl') == receipt['answers'], f'{name}/{arm}: not the answers whose hash was published')
        need(sorted(r['id'] for r in rows) == IDS, f'{name}/{arm}: other messages')
        need(receipt['requests'] == made[f'{files}/{ASKED[arm]}'] and receipt['level'] == '0' and receipt['prefill'] is True
             and [receipt['adapter'], receipt['adapter_config']] == (trained if arm == 'lora' else [None, None]), f'{name}/{arm}: not asked as planned')
        need(not any(r['think']['started'] for r in rows), f'{name}/{arm}: an answer at once began with a thought')
        return {r['id'] for r in rows if marked(desk, arm, r['answer']) == key[r['id']]}

    need(sorted(x.name for x in (answers/'reworded/once').iterdir() if x.is_dir()) == sorted(ASKED), 'other arms')
    for arm in ASKED:
        new = right('reworded/once', 'reworded', arm)
        table[arm] = dict(reworded=len(new))
        if arm in TEST:
            old = right(TEST[arm], 'step-1', arm)
            table[arm] |= dict(test=len(old), both=len(new & old), reworded_only=len(new - old), test_only=len(old - new), neither=len(IDS) - len(new | old))
    print(json.dumps(table, indent=1))


if __name__ == '__main__':
    main(*(Path(x).resolve() for x in sys.argv[1:]))
