"""Put three solved questions in front of each bin question, as earlier turns of the same chat.

usage: examples.py REQUESTS.jsonl STYLE OUT.jsonl [--first N]
The questions come from the #3 author's generator in the same held-out wording, at a public seed, so anyone can make them again. The
thoughts are written by code from the machine's own states. The turns are rendered as the model's chat template renders them and sit
inside the user's text, so bins.py asks them unchanged. No drawn question may be one of the examples.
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


STYLES = {'answers': None, 'steps': every_step, 'slice': only_what_counts}


def solved():
    rows = generate('heldout', len(PICKS), SEED)
    return [next(r for r in rows if r['set_id'].endswith(f'{n:04d}') and r['depth'] == d) for n, d in enumerate(PICKS)]


def before(style):
    """The solved turns, up to the opening of the user's next one."""
    out = ''
    for r in solved():
        thought = STYLES[style] and STYLES[style](r['program'], r['query'])
        out += (r['messages'][1]['content'] + END + (MODEL + THINK + thought + END if thought else '') + MODEL + TEXT + r['expected'] + END + STOP + USER + TEXT)
    return out


def ask(rows, style):
    shown, front = {r['messages'][1]['content'] for r in solved()}, before(style)
    out = []
    for r in rows:
        system, user = r['messages']
        if user['content'] in shown:
            raise ValueError('an example is one of the questions')
        out.append({**r, 'messages': [system, {**user, 'content': front + user['content']}]})
    return out


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('requests', type=Path)
    p.add_argument('style', choices=STYLES)
    p.add_argument('out', type=Path)
    p.add_argument('--first', type=int)
    args = p.parse_args()
    lines = [json.loads(x) for x in args.requests.read_text().splitlines()][:args.first]
    with args.out.open('x') as file:
        file.write(''.join(json.dumps(r) + '\n' for r in ask(lines, args.style)))
    print(args.style, len(lines), 'questions')
