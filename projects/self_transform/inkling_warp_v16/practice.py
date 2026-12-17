"""Pin the six-request preflight separately. Never rebuild any scored arm here."""
import json
from pathlib import Path
import sys
import build
from check_queue import select
from chronology import packed, digest


def check(folder, mode):
    root = folder/'worker/doppler'
    for d, file in ((root, 'closure.sha256'), (folder, 'transfer.sha256')):
        for line in (d/file).read_text().splitlines():
            h, rel = line.split('  ')
            assert digest((d/rel).read_bytes()) == h
    raw = (folder/'inputs.json').read_bytes()
    line = next(s for s in (root/'study.mjs').read_text().splitlines()
                if s.startswith('assert.equal(sha(input),'))
    values = json.loads(line.split('sha(input),',1)[1].split('[Number(sequence)]')[0])
    assert values[build.MODES.index(mode)] == digest(raw)
    data = json.loads(raw)
    assert data['mode'] == mode
    width = 2 if mode == 'smoke' else 20
    labels = len(data['feedback'])
    jobs = [v['job'] for v in data['cases']]
    assert labels == (4 if width == 2 else 320)
    assert len(jobs) == (6 if width == 2 else 480)
    assert len(set(jobs)) == width
    for i in range(0,len(jobs),width):
        assert set(jobs[i:i+width]) == set(jobs)
    print('validated', mode, len(jobs), labels, digest(raw))


if __name__ == '__main__':
    if not __debug__: raise SystemExit('Enable assertions')
    if sys.argv[1]=='check':
        check(Path(sys.argv[2]), sys.argv[3])
    else:
        assert sys.argv[1]=='build'
        src, dest, stream, tok = map(Path,sys.argv[2:])
        base = build.inputs
        def queue(t,p,m,o):
            if m != 'smoke': return base(t,p,m,o)
            return json.loads(select(packed(base(t,p,'plain',o)))[1])
        build.inputs = queue
        build.worker(src,dest,stream,tok,'smoke')
        check(dest,'smoke')
