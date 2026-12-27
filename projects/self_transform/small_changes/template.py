"""PLAN.md's request, its limits, and whether an item fits them.

usage: template.py ask ITEMS.jsonl QUESTIONS.jsonl       writes the requests for change.py, and prints a count
       template.py fit TOKENIZER.json CANDIDATES.jsonl   prints for each candidate its id, two token counts and whether it fits. Loads no model

One line of ITEMS holds id, language, name (the function to change), file (all of it, before the change) and message (the commit message). `ask` takes
nothing else, so neither the true change nor its test can reach Inkling by this way. A line of CANDIDATES also holds `function`, the true new one.
The message stands after the file, because 20 of Inkling's 24 blocks see only the latest 1,024 tokens directly.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

COUNTS = 10, 11, 12  # as many requests as the plan allows
REQUEST, FUNCTION, THOUGHT, ANSWER = 3600, 1730, 2415, 2170  # the most tokens of a prompt, of the true function in a code block, of a thought and of an answer
TOKENIZER = 'b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'
FIELDS = {'id', 'language', 'name', 'file', 'message'}
ASK = '''This is a whole source file:

{fence}{language}
{file}
{fence}

Make the change that this commit message describes:

{quoted}

Change only the function `{name}`. The rest of the file stays as it is. Where the message leaves something open, keep what the function does now.

Reply with the complete new version of `{name}` in one code block, and with no other code.'''


def ask(item):
    fence = '`'*max(3, 1 + max((len(x) for x in re.findall('`+', item['file'])), default=0))  # longer than any in the file
    quoted = '\n'.join(('> ' + x).rstrip() for x in item['message'].strip().splitlines())
    return ASK.format(fence=fence, language=item['language'], file=item['file'].rstrip('\n'), quoted=quoted, name=item['name'])


def refused(item):
    """Why an item can't be asked, or None. The words name no item."""
    if set(item) != FIELDS or not all(isinstance(x, str) and x.strip() for x in item.values()):
        return 'an item needs exactly the five fields, each with a text'
    if not re.fullmatch(r'item-\d+', item['id']) or not re.fullmatch(r'[a-z]+', item['language']):
        return 'an id is item- and a number, and a language is one lower-case word'
    if item['name'] not in item['file']:
        return 'a function is not in its file'
    if any('<|' in x for x in item.values()):
        return "an item holds <|, which starts Inkling's own marks"
    return None


def lines(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines()]


def write(items, out):
    rows = lines(items)
    why = next(filter(None, map(refused, rows)), None)
    if why or len(rows) not in COUNTS or len({r['id'] for r in rows}) != len(rows):
        raise SystemExit(why or 'it takes 10 to 12 different items')
    # the worker expects a code field and three solved tasks, and no arm uses them
    Path(out).write_text(''.join(json.dumps(dict(id=r['id'], spec=ask(r), code='', shown=[{}]*3)) + '\n' for r in rows))
    print(len(rows), 'requests')


def whole(words, level='0.2'):
    """The whole prompt of a request, as quick.py builds it: the effort level, the request, and the start of Inkling's turn."""
    return ('<|message_system|><|content_text|>Thinking effort level: ' + level + '<|end_message|><|message_user|><|content_text|>' + words + '<|end_message|><|message_model|>')


def fit(tokenizer, candidates):
    from tokenizers import Tokenizer  # only this use needs the package
    if sha256(Path(tokenizer).read_bytes()).hexdigest() != TOKENIZER:
        raise SystemExit("not Inkling's tokenizer")
    tok, rows, good = Tokenizer.from_file(str(tokenizer)), lines(candidates), 0
    size = lambda text: len(tok.encode(text, add_special_tokens=False).ids)
    for row in rows:
        item = {k: v for k, v in row.items() if k != 'function'}
        why = refused(item) or (None if isinstance(row.get('function'), str) and row['function'].strip() else 'a candidate needs its true function')
        if why:
            raise SystemExit(why)
        request, function = size(whole(ask(item))), size(f"```{item['language']}\n{row['function']}\n```")
        fits = request <= REQUEST and function <= FUNCTION
        good += fits
        print(json.dumps(dict(id=item['id'], request=request, function=function, fits=fits)))
    print(good, 'of', len(rows), 'fit')


if __name__ == '__main__':
    uses = dict(ask=write, fit=fit)
    if len(sys.argv) != 4 or sys.argv[1] not in uses:
        raise SystemExit(__doc__)
    uses[sys.argv[1]](*sys.argv[2:])
