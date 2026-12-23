"""Put one or three solved questions in front of each bin question, as earlier turns of the same chat.

usage: examples.py REQUESTS.jsonl STYLE OUT.jsonl [--first N] [--taught OPEN_REQUESTS.jsonl STATE_ANSWERS.jsonl STATE_THOUGHTS.jsonl]
The questions come from the #3 author's generator in the same held-out wording, at a public seed, so anyone can make them again. The
thoughts are written by code from the machine's own states. The turns are rendered as the model's chat template renders them and sit
inside the user's text, so bins.py asks them unchanged. No drawn question may be one of the examples.

The style `taught` shows #3's own thoughts instead, on three questions of the open draw that are past the 36 the styles are chosen on.
Its prompts hold thought text, so like that text they are not published, only pinned.
"""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from halo_state.generator import generate  # noqa: E402
from halo_state.machine import depends_on, run  # noqa: E402

SEED, PICKS = 20261223, (4, 8, 10)  # one question from each of three sets, by how many steps its answer depends on
THINK, END, MODEL, TEXT, STOP, USER = ('<|content_thinking|>', '<|end_message|>', '<|message_model|>', '<|content_text|>',
                                       '<|content_model_end_sampling|>', '<|message_user|>')


def states(program):
    """The counts before the first step and after every step."""
    start, steps = program['start'], program['operations']
    return [start, *(run(start, steps[:n]) for n in range(1, len(steps) + 1))]


def counts(names, state):
    return ', '.join(f'{n} {state[n]}' for n in names)


def every_step(program, query):
    """The new count of each bin a step changes, and nothing else."""
    seen = states(program)
    lines = [counts(program['start'], seen[0])]
    for n, step in enumerate(program['operations'], 1):
        changed = [b for b in step['bins'] if seen[n][b] != seen[n - 1][b]]
        lines.append(f'{n}. ' + (counts(changed, seen[n]) if changed else 'no change'))
    return '\n'.join([*lines, counts([query], seen[-1])])


def only_what_counts(program, query):
    """The bin that decides the answer, followed back from the question, then its count through the steps that matter."""
    steps, seen, live, held = program['operations'], states(program), query, {}
    needed = depends_on(steps, query)
    for n in reversed(needed):
        held[n] = live  # the bin that decides the answer once this step is done
        kind, bins = steps[n]['kind'], steps[n]['bins']
        if kind == 'copy' or kind == 'swap':
            live = bins[1] if live == bins[0] else bins[0]
    lines = ['Steps that matter for ' + query + ': ' + ', '.join(str(n + 1) for n in needed), counts([live], seen[0])]
    return '\n'.join([*lines, *(f'{n + 1}. {counts([held[n]], seen[n + 1])}' for n in needed)])


TAUGHT = 'fresh-heldout-bins-0010::depth-4', 'fresh-heldout-bins-0011::depth-8', 'fresh-heldout-bins-0012::depth-10'
# style: (what the thoughts show, which solved questions are shown)
STYLES = {'answers': (None, (0, 1, 2)), 'steps': (every_step, (0, 1, 2)), 'slice': (only_what_counts, (0, 1, 2)), 'one': (every_step, (2,))}


def solved():
    rows = generate('heldout', len(PICKS), SEED)
    return [next(r for r in rows if r['set_id'].endswith(f'{n:04d}') and r['depth'] == d) for n, d in enumerate(PICKS)]


def shown(style, saved=None):
    """The examples as (question, thought or None, answer). `saved` is #3's open questions, answers and thoughts, for `taught`."""
    if style == 'taught':
        asked, said, thoughts = ({r['id']: r for r in rows} for rows in saved)
        if any(not said[i]['ended'] or not said[i]['think']['closed'] or '<|' in thoughts[i]['text'] for i in TAUGHT):
            raise ValueError('a thought to show was cut off')
        return [(asked[i]['messages'][1]['content'], thoughts[i]['text'], said[i]['answer']) for i in TAUGHT]
    (show, picks), rows = STYLES[style], solved()
    return [(rows[n]['messages'][1]['content'], show and show(rows[n]['program'], rows[n]['query']), rows[n]['expected']) for n in picks]


def before(examples):
    """The solved turns, up to the opening of the user's next one."""
    return ''.join(question + END + (MODEL + THINK + thought + END if thought else '') + MODEL + TEXT + answer + END + STOP + USER + TEXT
                   for question, thought, answer in examples)


def ask(rows, examples):
    used, front = {question for question, _, _ in examples}, before(examples)
    out = []
    for r in rows:
        system, user = r['messages']
        if user['content'] in used:
            raise ValueError('an example is one of the questions')
        out.append({**r, 'messages': [system, {**user, 'content': front + user['content']}]})
    return out


def read(path):
    return [json.loads(x) for x in path.read_text().splitlines()]


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('requests', type=Path)
    p.add_argument('style', choices=[*STYLES, 'taught'])
    p.add_argument('out', type=Path)
    p.add_argument('--first', type=int)
    p.add_argument('--taught', type=Path, nargs=3)
    args = p.parse_args()
    if (args.style == 'taught') != bool(args.taught):
        p.error('--taught goes with the style taught')
    lines = ask(read(args.requests)[:args.first], shown(args.style, args.taught and [read(x) for x in args.taught]))
    with args.out.open('x') as file:
        file.write(''.join(json.dumps(r) + '\n' for r in lines))
    print(args.style, len(lines), 'questions')
