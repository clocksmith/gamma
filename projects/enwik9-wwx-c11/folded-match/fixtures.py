"""UBSan and stream checks for the extra vote, with Hybrid's replay harness."""
from pathlib import Path
import tempfile
from screen import run, variant

CASES = {
    "empty": b"",
    "boundary": b"A91_09z. ",
    "binary": bytes(range(256))*4,
    "fold": b"Zippy_12 [[Hello_World|hello world]] ZIPPY 34 [[hello_world|Hello World]]\n"*31,
}


if __name__ == "__main__":
    src = variant((run.BUILD/"wwx_beat.c").read_bytes())
    with tempfile.TemporaryDirectory() as d:
        run.BUILD = Path(d)
        (run.BUILD/"wwx_beat.c").write_bytes(src)
        run.DIGEST = run.sha(src)
        binary = run.build(True)
        for name, data in CASES.items():
            path = run.BUILD/name
            path.write_bytes(data)
            run.replay(binary, path, ["raw", "wrt", "auto"], check=True)
