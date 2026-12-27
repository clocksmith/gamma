"""Synthetic byte fixtures only. Call with CONTEXT pointing to the audited binary."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from adapt import scores, RIVALS, MODES
from labels import classes, repeated


class Tests(unittest.TestCase):
    def test_labels(self):
        self.assertEqual(classes(b"abc &quot; !\n"), b"\0"*4+b"\1"*6+b"\0"*3)
        self.assertEqual(repeated(b"a"*34), b"\0"+b"\1"*33)

    def test_bars(self):
        def records():
            return [dict(arm=a, condition=c, fixed=128, payload=p, total=p*7+128)
                    for a, p in dict.fromkeys(RIVALS, 300000).items() for c in ("warm","cold")] + [
                        dict(arm=a, condition=c, fixed=8128, payload=p, total=p*7+8128)
                        for a, p in zip(MODES, [280000, 400000, 279000, 279000], strict=True)
                        for c in ("cold", "warm") if (a,c)!=("A0","warm")]
        r = records()
        self.assertEqual(scores(r)["decision"], "b1")
        self.assertEqual(scores(r)["selected"], "A2_16")
        for row in r:
            if row["arm"]=="A2_22":
                row.update(payload=260000,total=7*260000+8128)
        self.assertEqual(scores(r)["decision"], "b2")
        r[-1].update(payload=310000,total=7*310000+8128)
        self.assertEqual(scores(r)["decision"], "b1")
        with self.assertRaisesRegex(ValueError, "grid"):
            scores(r[:-1])

    def test_coder(self):
        exe = os.environ["CONTEXT"]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            snap = root/"snapshot"
            for mode in (1,0,16,22):
                data = bytes(range(256))*2+b"hello world! "*5300+b"hello world?"
                def call(action, raw, valid=True):
                    argv = [exe, action, str(mode), str(len(data)), root/action,
                            snap if mode==0 or (mode==1 and action=="e") else "-"]
                    p = subprocess.run(argv, input=raw, capture_output=True)
                    self.assertEqual(p.returncode == 0, valid, p.stderr)
                    return p
                enc = call("e", data)
                stream = enc.stdout
                dec = call("d", stream)
                self.assertEqual(dec.stdout, data)
                self.assertEqual(dec.stderr, enc.stderr)
                self.assertEqual((root/"e").read_bytes(), (root/"d").read_bytes())
                self.assertEqual(stream[128], 0)
                self.assertEqual(len((root/"e").read_bytes()), len(data)*16)
                if mode==16:
                    for bad in (stream[:-1], stream+b"\0", b"X"+stream[1:],
                                stream[:128]+b"\1"+stream[129:], stream[:-1]+bytes([stream[-1]^1])):
                        call("d", bad, False)
