"""Injected trace faults. All inputs are synthetic or a successful practice run."""
import argparse
from copy import deepcopy
from pathlib import Path
import json
import unittest
import sys

from audit import observe, verify


class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trace = list(map(json.loads,(args.directory/'events.jsonl').read_bytes().splitlines()))
        cls.question = json.loads(args.input.read_bytes())["items"][0]

    def test_complete(self):
        info = verify(args.directory,args.input,args.transfer,True)
        self.assertEqual(info["first"],38)
        self.assertEqual(info["second"],39)

    def test_tampering(self):
        for label,value in [
            ("first count", lambda a,b,c: b["branches"].pop()),
            ("span probability", lambda a,b,c: b["branches"][1].update(logp=10)),
            ("wrong episode", lambda a,b,c: c.update(index=2)),
            ("bad digest", lambda a,b,c: b.update(signature="0"*64)),
            ("changed ids", lambda a,b,c: b.update(base=a["ids"][:-1])),
            ("wrong terminal row", lambda a,b,c: b.update(after="4"*64)),
            ("shared prefix", lambda a,b,c: a["signals"].update(n=38)),
            ("disagreement", lambda a,b,c: a["signals"].update(js=2.0)),
            ("altered clock", lambda a,b,c: c.update(ms=-1)),
            ("missing replay", lambda a,b,c: c.update(parity=False)),
        ]:
            with self.subTest(label):
                rows=deepcopy([r for r in self.trace if "index" in r])
                a,b,c=[next(r for r in rows if r["event"]==k) for k in ("base","panel","optional")]
                value(a,b,c)
                with self.assertRaises(ValueError):
                    observe(rows,self.question,0)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    for field in ("directory","input","transfer"):
        cli.add_argument(field,type=Path)
    args, extra = cli.parse_known_args()
    unittest.main(argv=[sys.argv[0],*extra])
