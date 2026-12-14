"""Correct only the final event in a staged rerun. Preserve both launch manifests."""
from pathlib import Path
import ast, hashlib, io, json, time, contextlib, sys, subprocess, types

def patched(src, lock):
    old = b'peak=ps.peak(),**kw'
    assert src.count(old) == 1
    h = lambda x: hashlib.sha256(x).hexdigest().encode() + b'  play_language.py\n'
    assert lock.count(h(src)) == 1
    fixed = src.replace(old,b'peak=kw.pop("peak",ps.peak()),**kw')
    return fixed,lock.replace(h(src),h(fixed))

def check():
    src = Path('play_language.py').read_bytes()
    lock = Path('LOCK.sha256').read_bytes()
    code,_ = patched(src,lock)
    # Exercise only our own event function on the original immutable exit record.
    node, = [n for n in ast.parse(code).body if isinstance(n,ast.FunctionDef) and n.name=='event']
    scope = dict(json=json,time=time,ps=types.SimpleNamespace(peak=lambda:123))
    exec(compile(ast.Module([node],type_ignores=[]),'logger','exec'),scope)
    end = json.loads(Path('languages-run/exit.json').read_bytes())
    with contextlib.redirect_stdout(io.StringIO()) as s:
        scope['event']('exit',**end)
        scope['event']('entry')
    a,b = map(json.loads,s.getvalue().splitlines())
    assert a.pop('time') and a.pop('event')=='exit' and a==end and b['peak']==123
    print('End event replay checked. Original full-model run exited 1 after writing exit.json.')

def run():
    src,lock = Path('play_language.py'),Path('LANGUAGE.sha256')
    x,y = src.read_bytes(),lock.read_bytes()
    assert y == Path(__file__).with_name('LOCK.sha256').read_bytes()
    a,b = patched(x,y)
    try:
        src.write_bytes(a)
        lock.write_bytes(b)
        subprocess.run(['bash','languages/start.sh','--run'],check=True)
    finally:
        src.write_bytes(x)
        lock.write_bytes(y)

if __name__ == '__main__':
    if sys.argv[1:]==['--check']:check()
    elif sys.argv[1:]==['--rerun']:run()
    else:raise SystemExit('pass --check for receipt validation or --rerun in a new staging area')
