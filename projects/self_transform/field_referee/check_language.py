"""Differentially check every visited mask against the original Python grammar.
No targets, model weights or GPU are involved. Pass the directory with grammar.mjs.
"""
import json
import os
from pathlib import Path
import random
import subprocess
import sys

from tokenizers import Tokenizer
from inputs import sha, TOKEN, DESKS_FILE

CHECK = r"""
import assert from 'node:assert/strict';
import {language} from './grammar.mjs';
import {readFileSync} from 'node:fs';
const {pack,traces}=JSON.parse(readFileSync(0,'utf8'));
let tested=0;
for(const [i,walks] of traces.entries()){
  const allow=language(pack,pack.items[i]);
  for(const walk of walks){
    const prefix=[];
    for(const [token,allowed] of walk){
      assert.deepEqual(allow(prefix),allowed);
      assert(allowed.includes(token));
      prefix.push(token);
      tested++;
    }
    assert.equal(prefix.at(-1),200010);
  }
}
console.log(tested,"matched prefix masks");
"""


def verify(root, payload, desks, token):
    # v15 reads both variable names on import. Its model loader is never called.
    os.environ["IW12_SERVICE"]=str(root)
    os.environ["MODEL"]=str(token.parent)
    sys.path.insert(0,str(root.parent/"inkling_warp_v15"))
    import call_language

    assert sha(token.read_bytes())==TOKEN
    assert sha(desks.read_bytes())==DESKS_FILE
    ref=call_language.Language(Tokenizer.from_file(str(token)),json.loads(desks.read_bytes()))
    pack=json.loads(payload.read_bytes())
    assert [list(r) for r in ref.labels]==pack["roles"]
    rng=random.Random(1017)
    traces=[]
    for q in pack["items"]:
        walks=[]
        for trial in range(12):
            g=ref.start(q["desk"],q["ids"])
            path=[]
            while g.phase!=-1:
                options=g.allowed()
                i=options[0 if trial==0 else -1] if trial<2 else rng.choice(options)
                path.append((i,options))
                g.feed(i)
            walks.append(path)
        traces.append(walks)
    subprocess.run(["node","--input-type=module","-e",CHECK],cwd=root,
                   input=json.dumps(dict(pack=pack,traces=traces)).encode(),check=True)


if __name__=="__main__":
    verify(*map(Path,sys.argv[1:]))
