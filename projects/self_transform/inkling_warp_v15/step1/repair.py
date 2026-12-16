"""Apply only an idle-buffer cleanup to the verified first worker. Keep all model and scoring inputs."""
from hashlib import sha256
from pathlib import Path
from sys import argv

PRE='024145a4b37c83ab270361545ce0208e81bbdb0d79b522f1d8327f0ca2e3c4d2'
POST='3cb5b8acdb6a6043721cf08e6654c8e2f2bc7eb6910a51d5d456fb81a79f2164'
PATCH="""    // Only dispose idle scratch. Retain all weights and history under the original device limit.
    const pool=getBufferPool(device);
    pool.clearPool();
    await pool.settleDeferredDestruction();"""
ROOT=Path(__file__).resolve().parent


def apply(where):
    original=(ROOT/'study.mjs').read_text()
    old='    pipe.reset();pages.reset();guard();await ready();position=calls=marks=width=0;'
    assert original.count(old)==1
    base=where/'closure.sha256'
    worker=where/'study.mjs'
    assert sha256(base.read_bytes()).hexdigest()==PRE
    assert worker.read_text()==original and not worker.is_symlink()
    updated=original.replace(old,old+'\n'+PATCH)
    prev=sha256(original.encode()).hexdigest()
    curr=sha256(updated.encode()).hexdigest()
    assert base.read_text().count(prev)==1
    closure=base.read_text().replace(prev,curr)
    assert sha256(closure.encode()).hexdigest()==POST
    worker.write_text(updated)
    base.write_text(closure)
    print(POST)


if __name__=='__main__':
    apply(Path(argv[1]))
