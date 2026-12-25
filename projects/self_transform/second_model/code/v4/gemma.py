"""Gemma answers every question once, at once and without a thought. Runs on Orin and talks only to Ollama there.

usage: gemma.py NAME [--pause SECONDS]      reads NAME-requests.jsonl and NAME-examples.jsonl, writes the folder NAME
       gemma.py NAME --unload               unloads the model that this run left behind, if nobody else has used it since
The prompt is G1's own: the system line, the three solved examples as earlier turns, the tables, the rules and the question. Greedy, a fixed seed, no
penalty for repeated words, at most 200 tokens, one question at a time. It never prints a question or an answer.

It looks before every question, and at the memory once a second while it waits. It stops, unloads the model and says why if
  7 less than 10 GB of memory is available          10 the service beside it restarted or isn't active
  6 Ollama holds a model that isn't ours            4 a thought was written
  8 a prompt doesn't fit          5 somebody stopped it          1 anything else
One stop leaves the model loaded:
  11 somebody else uses it too, as far as that shows (Ollama's list of models, and its log if we may read it). Then it is theirs to keep, and Ollama drops
     it by itself. If we stop for another reason and see then that they use it, it stays as well, except after 7 and 10: there the memory comes first.
It resumes nothing, restarts nothing and changes no setting. How long Ollama keeps the model is set in our own requests alone.
"""
import argparse
from datetime import datetime
from hashlib import sha256
import http.client
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import sys
import threading
import time

HOST, PORT = '127.0.0.1', int(os.environ.get('OLLAMA_PORT', '11434'))
MODEL, SERVICE = 'gemma4:26b', 'reploid-qwen35b-orin'
MARK = '\n\nQuestion: '
CAP, SEED, WIDE, SPARE, STEP = 200, 1, 3072, 32, 256  # tokens: an answer, -, the context while prompts are counted, some room, and what a context is a multiple of
LOW, UNLOAD = 10., 100  # gigabytes; and the most seconds for unloading. steps.sh gives systemd's stop more than twice that, because gemma.sh may try again
KEEP = 431  # seconds that Ollama keeps the model after a request of ours. An odd number, so that somebody else's request shows
HIDDEN = 12  # tokens that may be written beside the answer: the marks of an empty thought and the end
ALL = 1217
OTHERS = re.compile(r'POST\s+"/(?:api/(?:chat|generate|embed|embeddings)|v1/[^"]*)"')
TICK = float(os.environ.get('TICK', '1'))


class Stop(Exception):
    def __init__(self, code, why):
        super().__init__(why)
        self.code = code


def memory():
    text = Path(os.environ.get('MEMINFO', '/proc/meminfo')).read_text()
    return int(re.search(r'MemAvailable:\s+(\d+)', text).group(1))*1024/1e9


def command(*words):
    got = subprocess.run(words, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, universal_newlines=True)
    return got.stdout if got.returncode == 0 else ''


def service():
    """How often the service beside us restarted, and whether it is active."""
    said = dict(x.split('=', 1) for x in command('systemctl', '--user', 'show', SERVICE, '-p', 'NRestarts', '-p', 'ActiveState').splitlines() if '=' in x)
    return said.get('NRestarts', 'unknown'), said.get('ActiveState', 'unknown')


class Ollama:
    """Our requests, one at a time, and what shows of anybody else's."""

    def __init__(self, mark):
        self.mark = mark  # a file that is there while a model of ours may be loaded. Its time is the last at which we know that we used it
        self.least, self.sent, self.since, self.ended, self.loads, self.start = memory(), 0, None, None, False, int(time.time())
        self.log = next((x for x in (('journalctl',), ('journalctl', '--user')) if self.readable(x)), None)
        self.before = self.lines()
        self.restarts = service()
        self.letters, self.bare = 0, None  # see `size` and `beside`

    @staticmethod
    def readable(how):
        last = command(*how, '-u', 'ollama', '-n', '1', '-o', 'cat', '--no-pager')
        return bool(last.strip()) and 'No entries' not in last

    def lines(self):
        """How many requests for an answer Ollama's log shows since we started."""
        said = command(*self.log, '-u', 'ollama', '--since', '@%d' % self.start, '-o', 'cat', '--no-pager') if self.log else ''
        return sum(bool(OTHERS.search(x)) for x in said.splitlines())

    def call(self, path, body=None, wait=900):
        """One request. Memory is watched while it runs, and the connection is cut if we have to stop."""
        link, out = http.client.HTTPConnection(HOST, PORT, timeout=wait), {}

        def go():
            try:
                link.request('GET' if body is None else 'POST', path, None if body is None else json.dumps(body), {'Content-Type': 'application/json'})
                got = link.getresponse()
                out.update(status=got.status, text=got.read().decode())
            except Exception as e:
                out.update(status=0, text=repr(e))
        work = threading.Thread(target=go, daemon=True)
        work.start()
        try:
            while work.is_alive():
                work.join(TICK)
                self.room()
        except BaseException:
            try:
                link.sock.shutdown(socket.SHUT_RDWR)  # Ollama drops a request whose caller is gone
            except (AttributeError, OSError):
                pass
            raise
        finally:
            link.close()
        if out['status'] != 200:
            raise Stop(1, 'Ollama answered %s to %s: %s' % (out['status'], path, out['text'][:200]))
        return json.loads(out['text'])

    def room(self):
        now = memory()
        self.least = min(self.least, now)
        if now < LOW:
            raise Stop(7, 'only %.1f GB of memory available' % now)

    def held(self):
        return self.call('/api/ps', wait=30).get('models') or []

    def look(self):
        """Before every question: memory, the models that Ollama holds, the service beside us, and Ollama's log."""
        self.room()
        held = self.held()
        if not self.loads and held:
            raise Stop(6, 'Ollama holds a model that this run did not load: ' + ', '.join(x['name'] for x in held))
        others = [x['name'] for x in held if x['name'] != MODEL]
        if others:
            raise Stop(6, 'Ollama holds a model that is not ours: ' + ', '.join(others))
        if self.ended and not held:
            raise Stop(6, 'Ollama no longer holds our model, and we did not unload it')
        if self.ended and not self.ours(held[0]):
            time.sleep(TICK)  # Ollama writes the time down a moment after its answer
            held = self.held()
            if held and not self.ours(held[0]):
                raise Stop(11, "somebody else uses our model: it was last used at another time than our last answer's")
        now = service()
        if now != self.restarts or now[1] != 'active':
            raise Stop(10, '%s: restarts and state were %s and are %s' % (SERVICE, self.restarts, now))
        if self.lines() - self.before > self.sent:
            raise Stop(11, "Ollama's log shows a request that is not ours, and only our model is loaded, so somebody else may use it")

    @staticmethod
    def until(model):
        """The time until which Ollama keeps a model, or None if it doesn't say so."""
        found = re.match(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.\d+)?(Z|[+-]\d\d:\d\d)$', model.get('expires_at', ''))
        return found and datetime.strptime(found.group(1) + found.group(2).replace('Z', '+00:00').replace(':', '')[-5:], '%Y-%m-%dT%H:%M:%S%z').timestamp()

    def ours(self, model):
        """Less our own time to keep the model, the time until which Ollama keeps it is when it was last used. Was that us?"""
        until = self.until(model)
        return until is None or self.since - 6 < until - KEEP < self.ended + 6

    def post(self, path, most, context, **body):
        """One request to the model. If it is cut, the model was last used by us at some time between `since` and `ended`."""
        begin = time.time()
        self.since, self.loads, self.sent = self.since or begin, True, self.sent + 1
        try:
            got = self.call(path, dict(model=MODEL, stream=False, truncate=False, shift=False, keep_alive='%ds' % KEEP, options=dict(
                temperature=0, top_k=1, seed=SEED, num_predict=most, num_ctx=context, repeat_penalty=1.0, presence_penalty=0.0, frequency_penalty=0.0), **body))
            self.since = time.time()
            return got, self.since - begin
        finally:
            self.ended = time.time()
            os.utime(str(self.mark), (self.since, self.since))

    def ask(self, messages, context, most, scores):
        return self.post('/api/chat', most, context, messages=messages, think=False, **(dict(logprobs=True) if scores else {}))

    def size(self, text, context):
        """How many tokens a text has, by Ollama's own count. Every text gets another letter before it, so that Ollama never has it read already."""
        self.letters += 1
        return self.post('/api/generate', 1, context, prompt=chr(65 + self.letters % 26) + '\n' + text, raw=True)[0].get('prompt_eval_count', 0)

    def unload(self, force=False):
        """Gives the model's memory back and waits until Ollama no longer lists it: 'gone'. Or 'left', if somebody else uses the model, or 'held', if it
        would not go. With `force` it doesn't matter who uses it."""
        self.room = lambda: None
        end, asked, trouble = time.time() + UNLOAD, 0, False
        while time.time() < end:
            try:
                model = next((x for x in self.held() if x['name'] == MODEL), None)
                if not model:
                    return 'gone'
                if asked:  # Ollama keeps it no longer. If it does, somebody has loaded it again
                    theirs = (self.until(model) or 0) > time.time() + 30
                else:
                    theirs = not force and not self.ours(model)
                if theirs:
                    return 'left'
                if time.time() - asked > 20:
                    asked = time.time()
                    self.call('/api/generate', dict(model=MODEL, keep_alive=0), 30)
            except Stop as e:
                if not trouble:
                    print('while unloading:', e, flush=True)
                trouble = True
            time.sleep(TICK)
        return 'held'


UNLOADED = dict(gone='the model is unloaded', left='THE MODEL STAYS LOADED, because somebody else uses it. Ollama drops it by itself', held='THE MODEL IS STILL LOADED')


def answer(got):
    """The answer, the log-probabilities of its tokens, and how many tokens were written beside it. The last two are None if no scores came back, or if
    their tokens are not the answer's: nothing here can count the tokens of a text, only Ollama can (`beside`)."""
    said = got['message']
    text, wrote, given = said.get('content') or '', got.get('eval_count', 0), got.get('logprobs') or []
    if said.get('thinking') or re.search(r'<\|?(?:channel|think)|<channel\|>', text):
        raise Stop(4, 'a thought was written')
    pieces, scores = [x['token'] for x in given], [x['logprob'] for x in given]
    ends = range(len(pieces), max(-1, len(pieces) - 3), -1)  # the last ones may be marks of the end
    at = next((slice(a, b) for b in ends for a in range(b + 1) if ''.join(pieces[a:b]).strip() == text.strip()), None) if given else None
    if at is None:
        return text, None, None
    return text, [round(x, 5) for x in scores[at]] or None, few(wrote - len(pieces[at]))


def few(hidden):
    if hidden > HIDDEN:
        raise Stop(4, '%d tokens were written beside the answer: a thought?' % hidden)
    return hidden


def beside(ollama, text, wrote, context):
    """The same count without scores: the tokens written, less the tokens that the answer has when Ollama reads it."""
    ollama.bare = ollama.bare or ollama.size('', context)
    return few(wrote - (ollama.size(text, context) - ollama.bare if text else 0))


def count(ollama, prompts):
    """The tokens of the longest prompt on each database, the smallest context that holds them and an answer, and whether scores come back."""
    longest = {}
    for opening, messages in prompts.values():
        size = sum(len(m['content']) for m in messages)
        if size > longest.get(opening, (0,))[0]:
            longest[opening] = size, messages
    ordered = sorted(longest.values(), key=lambda x: -x[0])
    try:
        first, seconds = ollama.ask(ordered[0][1], WIDE, 1, True)
    except Stop as e:
        if e.code != 1 or 'logprob' not in str(e):
            raise
        first, seconds = ollama.ask(ordered[0][1], WIDE, 1, False)  # an Ollama that refuses them
    scores, tokens = bool(first.get('logprobs')), [first.get('prompt_eval_count', 0)]
    for _, messages in ordered:  # the longest once more: if Ollama left out what it still knows, the two counts would differ
        ollama.look()
        tokens.append(ollama.ask(messages, WIDE, 1, scores)[0].get('prompt_eval_count', 0))
    if tokens[0] != tokens[1]:  # an older Ollama that leaves out what it still knows. Only the first count is whole then
        print('Ollama counts only the tokens that it reads anew, so the longest prompt gets a fifth more room', flush=True)
        tokens = [int(1.2*tokens[0])]
    need = max(tokens) + CAP + SPARE
    if need > WIDE:
        raise Stop(8, 'the longest prompt has %d tokens' % max(tokens))
    return -(-need//STEP)*STEP, max(tokens), scores, seconds


def run(name, pause):
    out = Path(name)
    out.mkdir(mode=0o700)
    read = lambda f: [json.loads(x) for x in Path(f).read_text().splitlines()]
    asks, shown = read(name + '-requests.jsonl'), read(name + '-examples.jsonl')
    turns = [dict(role=who, content=x[what]) for x in shown for who, what in (('user', 'question'), ('assistant', 'answer'))]
    prompts = {r['id']: (r['messages'][-1]['content'].rsplit(MARK, 1)[0], [*r['messages'][:-1], *turns, r['messages'][-1]]) for r in asks}
    if len(prompts) != len(asks) or any(x['thought'] for x in shown):
        raise Stop(8, 'an id twice, or an example with a thought')
    order = list(dict.fromkeys(opening for opening, _ in prompts.values()))
    ids = sorted(prompts, key=lambda i: order.index(prompts[i][0]))  # questions on one database side by side, so that Ollama may keep what they share
    ollama, stopped, left = Ollama(out/'loaded'), None, 'gone'
    print('service %s: restarts %s, %s' % (SERVICE, *ollama.restarts), '| available %.1f GB' % ollama.least, "| Ollama's log", 'is read' if ollama.log else 'may not be read, so only its list of models shows others', flush=True)
    try:
        ollama.look()
        find = lambda: next((x for x in ollama.call('/api/tags', wait=30)['models'] if x['name'] == MODEL), None)
        model, version = find(), ollama.call('/api/version', wait=30)['version']
        if not model:
            raise Stop(1, MODEL + ' is not there')
        if memory() < 1.2*model['size']/1e9 + LOW:
            raise Stop(7, '%.1f GB available, and the model needs %.1f' % (memory(), 1.2*model['size']/1e9 + LOW))
        (out/'loaded').touch()
        context, longest, scores, load = count(ollama, prompts)
        print('Ollama', version, MODEL, model['digest'][:12], model.get('details', {}).get('quantization_level'), '| longest prompt', longest, 'context', context, '| scores of tokens', 'yes' if scores else 'no', '| first request %.0f s' % load, flush=True)
        ollama.look()
        _, again = ollama.ask(prompts[ids[0]][1], context, 1, scores)  # loads it once more, with the smaller context
        rows, begin = [], time.time()
        for n, i in enumerate(ids):
            if n and pause:
                time.sleep(pause)
            ollama.look()
            got, seconds = ollama.ask(prompts[i][1], context, CAP, scores)
            text, logp, hidden = answer(got)
            if got['prompt_eval_count'] + CAP > context:
                raise Stop(8, 'a prompt of %d tokens in a context of %d' % (got['prompt_eval_count'], context))
            if hidden is None and got.get('eval_count', 0) - len(text)//2 > HIDDEN:  # more than an answer of this length can have: count at once
                hidden = beside(ollama, text, got['eval_count'], context)
            rows.append(dict(id=i, answer=text, ended=got.get('done_reason') == 'stop', tokens=got.get('eval_count', 0), hidden=hidden, prompt_tokens=got['prompt_eval_count'], cached=got.get('prompt_eval_cached_count'),
                             seconds=round(seconds, 3), logp=logp))
            for f, x in (('records.jsonl', rows[-1]), ('answers.jsonl', dict(id=i, answer=text))):
                with (out/f).open('a') as file:
                    file.write(json.dumps(x) + '\n')
            if (n + 1) % 25 == 0 or n + 1 == len(ids):
                print(n + 1, '/', len(ids), '| %.2f s a question, least memory %.1f GB' % ((time.time() - begin)/(n + 1), ollama.least), flush=True)
        for r in rows:  # the others that came without scores, all at the end, because Ollama would forget the tables in between
            if r['hidden'] is None:
                ollama.look()
                r['hidden'] = beside(ollama, r['answer'], r['tokens'], context)
        (out/'records.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
        ollama.look()
        wall, shown_there = time.time() - begin, ollama.lines() - ollama.before if ollama.log else None
        if find()['digest'] != model['digest']:
            raise Stop(1, 'the model changed during the run')
    except Stop as e:
        stopped = e
        raise
    finally:
        for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(s, signal.SIG_IGN)
        if ollama.loads:
            code = stopped.code if stopped else 0
            left = 'left' if code == 11 else ollama.unload(force=code in (7, 10))
            print(UNLOADED[left], flush=True)
            if left != 'held':
                (out/'loaded').unlink()  # so that gemma.sh doesn't unload it either
            if stopped and left == 'left':
                stopped.code = 11
    each, slow = sum(r['seconds'] for r in rows)/len(rows), max(r['seconds'] for r in rows)
    known, bare = [r['cached'] for r in rows if r['cached'] is not None], sum(not r['logp'] and bool(r['answer'].strip()) for r in rows)
    receipt = dict(count=len(rows), model=MODEL, digest=model['digest'], quantization=model.get('details', {}).get('quantization_level'), ollama=version, context=context, longest_prompt=longest, answer_cap=CAP, seed=SEED, pause=pause,
                   scores=scores, restarts=ollama.restarts[0], our_requests=ollama.sent, requests_in_the_log=shown_there, left_loaded=left == 'left', without_scores=bare, least_memory_gb=round(ollama.least, 1), seconds=round(wall, 1), load_seconds=round(load + again, 1), seconds_a_question=round(each, 3),
                   written=sum(r['tokens'] for r in rows), hidden=sum(r['hidden'] for r in rows), read=sum(r['prompt_tokens'] for r in rows), cached=sum(known) if known else None, not_ended=sum(not r['ended'] for r in rows),
                   **{f.split('.')[0]: sha256((out/f).read_bytes()).hexdigest() for f in ('answers.jsonl', 'records.jsonl')})
    (out/'receipt.json').write_text(json.dumps(receipt, indent=1))
    print('%d answers, %.2f s a question, the slowest %.2f, least memory %.1f GB' % (len(rows), each, slow, ollama.least))
    print('tokens: %d read, %s of them from the cache, %d written, %d beside the answers. No thought.' % (receipt['read'], receipt['cached'] if known else 'unknown', receipt['written'], receipt['hidden']))
    print('restarts of %s: still %s. Ollama\'s log shows %s requests, and ours were %d.' % (SERVICE, ollama.restarts[0], 'no' if shown_there is None else shown_there, ollama.sent))
    print('answers without scores of their own: %d%s' % (bare, '' if scores else ', because this Ollama gives none'))
    wait = wall/len(rows)
    print('%d questions would take %.1f hours, looks and pauses included, and %.1f if all were as slow as the slowest' % (ALL, *((x*ALL + load + again)/3600 for x in (wait, wait - each + slow))), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('name', nargs='?', choices=('practice', 'full'))
    p.add_argument('--pause', type=float, default=0., help='seconds between two questions, at most 300')
    p.add_argument('--unload', action='store_true')
    args = p.parse_args()
    if not (args.name and 0 <= args.pause <= 300):
        p.error('practice or full, and a pause of 0 to 300 seconds')
    os.umask(0o077)

    def halt(number, _):
        raise Stop(5, 'stopped from outside, signal %d' % number)
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s, halt)
    try:
        if args.unload:
            mark = Path(args.name, 'loaded')
            ollama = Ollama(mark)
            ollama.since, ollama.ended = mark.stat().st_mtime, time.time()
            left = ollama.unload()
            print(UNLOADED[left], flush=True)
            if left != 'held':
                mark.unlink()
            sys.exit(dict(gone=0, left=11, held=1)[left])
        else:
            run(args.name, args.pause)
    except Stop as e:
        print('STOPPED:', e, flush=True)
        os._exit(e.code)  # a cut request may still hold a thread


if __name__ == '__main__':
    main()
