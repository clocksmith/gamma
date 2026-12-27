"""PLAN.md's request, from the parts that the reviewer hands over. usage: template.py ITEMS.jsonl QUESTIONS.jsonl

One line of ITEMS holds id, language, name (the function to change), file (all of it, before the change) and message (the commit message). Nothing else
is taken, so neither the true change nor its test can reach Inkling by this way. QUESTIONS is what change.py reads. It prints a count and no item.
The message stands after the file, because 20 of Inkling's 24 blocks see only the latest 1,024 tokens directly.
"""
import json
from pathlib import Path
import re
import sys

COUNT, BYTES = 12, 4000  # requests, and the most bytes of a file and its message together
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
    if len((item['file'] + item['message']).encode()) > BYTES:
        return 'a file and its message are too long'
    if item['name'] not in item['file']:
        return 'a function is not in its file'
    if any('<|' in x for x in item.values()):
        return "an item holds <|, which starts Inkling's own marks"
    return None


def main(items, out):
    rows = [json.loads(x) for x in Path(items).read_text().splitlines()]
    why = next(filter(None, map(refused, rows)), None)
    if why or len(rows) != COUNT or len({r['id'] for r in rows}) != COUNT:
        raise SystemExit(why or f'it takes {COUNT} different items')
    # the worker expects a code field and three solved tasks, and this arm uses neither
    Path(out).write_text(''.join(json.dumps(dict(id=r['id'], spec=ask(r), code='', shown=[{}]*3)) + '\n' for r in rows))
    print(len(rows), 'requests')


if __name__ == '__main__':
    main(*sys.argv[1:])
