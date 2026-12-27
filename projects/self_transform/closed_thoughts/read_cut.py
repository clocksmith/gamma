"""PLAN.md's replay: read stored thoughts up to the limit once more and write down how doubtful each forced choice looks. It knows no key and prints no text.

usage: read_cut.py OUT.json REQUESTS.jsonl STORED THOUGHTS.jsonl [--count]
STORED is lora_function/swift/more/evidence/more1, and THOUGHTS the private file of its stock arm. read_cut.sh starts it on the processor,
in a folder that holds what CLOSED-PINS.sha256 names. Prompt, thought up to the limit, closing marks and the forced choice go through
stock Inkling in one piece, then the question whether the answer is right. Nothing from after the limit enters a number: the whole thought and
its length are used only to check that the stored text is the one whose hash was published. A thought counts as cut if it has LIMIT tokens. The runner
stops there without asking for another token, so nobody knows whether it would have closed.
Higher means more doubtful, except in `choice`.
"""
import argparse
import json
import os
from pathlib import Path

import torch

import brief
import cpu
import g1_read
import quick
import record
import simple
import think
from common import check, clock, inputs, sha, write
from inkling import TOKENIZER

LIMIT, EARLIER, CUT = 100, (60, 80), 211  # the limit, the two earlier readings, and how many thoughts the host counted as cut
ASK = 'Is this answer right? Answer Yes or No.'
RATE, MOST, SAME = .0471, 3300, .98  # seconds a token as measured, the most seconds of reading, and the least share of thought tokens that Inkling chooses again
ORDINARY = 'request', 'length', 'cut', 'changed80', 'changes', 'margin', 'entropy', 'closing', 'thought_logp', 'asked'
INNER = 'pass2_thought', 'experts', 'pass2_choice'
lines = g1_read.lines


def stored(text, requests, folder, thoughts):
    """The rows to read, from the published run and the private thoughts. Refuses anything that isn't what was published."""
    receipt = json.loads((folder/'receipt.json').read_text())
    names = ['stock/calls.jsonl', *(f'rivals/cap-{n}.jsonl' for n in (*EARLIER, LIMIT))]
    check(receipt['model'] == cpu.PIN and receipt['tokenizer'] == TOKENIZER and receipt['data'] == sha(requests), 'another model or other requests')
    check(all(receipt['files'][n] == sha(folder/n) for n in names), 'a stored file is not the published one')
    calls, *caps = ({r['id']: r for r in lines(folder/n)} for n in names)
    asked, words = inputs(requests), {r['id']: r['text'] for r in lines(thoughts)}
    ready = {r['id']: r for r in brief.prepare(text.tok, asked, 'full')}
    check(set(ready) == set(calls) == set(words) and all(set(c) == set(ready) for c in caps), 'the ids')
    opener, end, reply, start, _ = text.special
    question, rows, odd = text.code(quick.STOP + '<|message_user|>' + think.TEXT + ASK + think.END + think.MODEL + think.TEXT), [], 0
    for r in asked:
        p, call, (early, late, cap) = ready[r['id']], calls[r['id']], (c[r['id']] for c in caps)
        check(p['prompt_sha'] == call['prompt_sha'], 'another prompt')
        ids = text.code(words[r['id']])
        thought = ids[:LIMIT]
        if simple.digest(ids) != call['think']['sha'] or simple.digest(thought) != cap['sha'] or len(thought) != cap['thought_tokens'] or not thought:
            odd += 1
            continue
        option = text.code(' ' + r['options'][cap['choice']])
        shared = len(p['answer']) - len(text.code('Answer:'))
        check(option[shared] == p['first'][cap['choice']], 'the option')
        whole = [*p['start'], opener, *thought, end, reply, start, *p['answer']]
        rows.append(dict(id=r['id'], whole=[*whole, *option[shared:], end, *question], thought=list(range(len(p['start']) + 1, len(p['start']) + 1 + len(thought))), said=len(whole) - 1, first=p['first'],
                         stored=cap['choice'], request=len(p['start']), cut=int(len(thought) == LIMIT), changed80=int(late['choice'] != cap['choice']),
                         changes=int(late['choice'] != cap['choice']) + int(early['choice'] != late['choice'])))
    check(not odd, f'{odd} of {len(asked)} thoughts encode otherwise than they were written. No answer may be left out, so nothing is read')
    return rows


def numbers(model, watch, row, votes, end):
    watch.fresh()
    h = model.read(row['whole'], g1_read.Whole())
    check(len(watch.ends) == 3 and len(watch.leads) == 48, 'three passes and 48 visits')
    seen = g1_read.written(model, dict(row, answer=[]), h, watch.ends[1], torch.stack(watch.leads).min(0).values)  # logp, lead, chosen again, logp after pass 2, experts
    capped, early = lambda x: 30*torch.tanh((x @ model.head.T)/30), record.rms(watch.ends[1][row['said']])*model.d['model.norm.weight']
    options, before = capped(h[row['said']])[row['first']], capped(early)[row['first']]
    choice, chance = int(options.argmax()), options.softmax(0)
    ahead = lambda s, k: float(s[k] - torch.cat([s[:k], s[k + 1:]]).max())
    last = capped(h[row['thought'][-1]])
    yes, no = capped(h[-1])[votes].tolist()
    mean = lambda k: sum(seen[p][k] for p in row['thought'])/len(row['thought'])
    out = dict(id=row['id'], choice=choice, request=row['request'], length=len(row['thought']), cut=row['cut'], changed80=row['changed80'], changes=row['changes'], margin=-ahead(options, choice),
               entropy=float(-(chance*chance.clamp(min=1e-30).log()).sum()), closing=-ahead(last, end), thought_logp=-mean(0), asked=no - yes,
               pass2_thought=mean(0) - mean(3), experts=-mean(4), pass2_choice=-ahead(before, choice))
    return out, choice == row['stored'], sum(int(seen[p][2]) for p in row['thought'])


def read(args):
    begin, root = clock(), Path(os.environ['MODEL'])
    text = g1_read.Text(root)
    rows = stored(text, args.requests, args.stored, args.thoughts)
    many = sum(len(r['whole']) for r in rows)
    print(len(rows), 'answers,', sum(r['cut'] for r in rows), 'cut. Tokens to read', many, 'seconds expected', round(many*RATE), flush=True)
    check(sum(r['cut'] for r in rows) == CUT, f'not the {CUT} cut thoughts that the host counted')
    check(many*RATE <= MOST, 'this takes longer than the plan allows')
    if args.count:
        return
    model, same = g1_read.load(root, text)
    watch, found, start = record.Watch(), [], clock()
    with watch.on(model):
        for n, row in enumerate(rows, 1):
            found.append(numbers(model, watch, row, text.votes, text.special[1]))
            if n % 24 == 0:
                print(n, '/', len(rows), 'seconds', round((clock() - start)/1e9), flush=True)
    recovered, again = sum(x[1] for x in found), sum(x[2] for x in found)/sum(len(r['thought']) for r in rows)
    valid = recovered == len(rows) and again >= SAME
    print('stored choices recovered', recovered, 'of', len(rows), 'thought tokens chosen again', round(again, 4), 'seconds a token', round((clock() - start)/1e9/many, 4), flush=True)
    write(args.output, dict(rows=[x[0] for x in found], valid=valid, recovered=recovered, chosen_again=again, limit=LIMIT, ask=ASK, model=cpu.PIN, tokens_read=many, read_ns=clock() - start, all_ns=clock() - begin,
                            parity=same, modules=quick.engine(), requests=sha(args.requests), thoughts=sha(args.thoughts), reader=sha(__file__)))
    check(valid, 'void: the replay is not the stored run')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('requests', type=Path)
    p.add_argument('stored', type=Path)
    p.add_argument('thoughts', type=Path)
    p.add_argument('--count', action='store_true', help='check every stored file and count the tokens, without the model')
    with torch.inference_mode():
        read(p.parse_args())
