"""Ask for the 16 dev functions in Python and JavaScript while each Hemlock edit is on.

python3 leak.py OUT FOLD_RUN   FOLD_RUN holds the ten .stfl files named in OUTPUTS-8.sha256
"""
from contextlib import nullcontext
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'inkling_warp_v14'))
TONGUES = ('Python', 'JavaScript')


def reword(prompt, tongue):
    head = 'Write a Hemlock function named '
    if not prompt.startswith(head) or prompt.count('Hemlock') != 1:
        raise ValueError('request')
    return prompt.replace('Hemlock', tongue)


def main(out, run):
    import live
    from common import NAMES, SHAPES, check, emit, runtime, sha
    from play import stamps
    import fold
    runtime('lora_function_leak', 'dev-prompts.json')
    locked = {n: d for d, n in (x.split() for x in (HERE / 'OUTPUTS-8.sha256').read_text().splitlines())}
    files = {f'{a}-{o}': (run / f'{a}-{o}.stfl').read_bytes() for o in 'ab' for a in fold.ARMS}
    check(all(sha(b) == locked[n + '.stfl'] for n, b in files.items()), 'edit files')
    tok = live.attach()
    original = live.packet
    items = {}
    for tongue in TONGUES:
        live.packet = lambda label, answers=False, s=tongue: [{**q, 'prompt': reword(q['prompt'], s)} for q in original(label)]
        items[tongue] = live.rows(tok, 'dev')
        check(len(items[tongue]) == 16, 'requests')
    live.packet = original
    session = live.Resident(tok)
    initial = stamps(session.weights)
    t = fold.t
    mix = t.randperm(SHAPES[fold.VALUE][1], generator=t.Generator().manual_seed(94))

    def edit(blob):
        arm, r, g, a, b, curve = fold.unpack(blob, SHAPES[fold.VALUE])
        return fold.linked(session.model.attention, fold.Link(arm, r, g, a, b, curve, mix), NAMES)
    arms = {'stock': nullcontext, **{n: lambda b=b: edit(b) for n, b in files.items()}, 'public': session.teacher}
    for name, on in arms.items():
        with on():
            for tongue in TONGUES:
                session.decode(items[tongue], f'{name}-{tongue}', out)
        check(stamps(session.weights) == initial, 'weights moved')
        session.verify(name, full=True)
    emit(event='complete', arms=len(arms), **initial)


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
