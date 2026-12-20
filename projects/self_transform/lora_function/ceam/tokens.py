"""Count prompt tokens as the worker frames them. usage: tokens.py TOKENIZER.json REQUESTS.jsonl ..."""
import json
from pathlib import Path
from statistics import median
import sys

from tokenizers import Tokenizer

FRAME = ('<|message_system|><|content_text|>Thinking effort level: 0.2<|end_message|><|message_user|><|content_text|>',
         '<|end_message|><|message_model|>')


def counter(path):
    tok = Tokenizer.from_file(str(path))
    return lambda ask: len(tok.encode(ask.join(FRAME), add_special_tokens=False).ids)


if __name__ == '__main__':
    count = counter(sys.argv[1])
    for path in sys.argv[2:]:
        n = [count(json.loads(x)['ask']) for x in Path(path).read_text().splitlines()]
        print(path, len(n), 'prompts; shortest', min(n), 'median', median(n), 'longest', max(n))
