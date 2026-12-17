"""Insert trusted private storage into the immutable history engine at build time."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'branch'))
from package import sha,replace
PAGE='1aacffc532213e8e75f355caff6d10b1b4ddc969db7e8eb4a7cde4c7d5c22d7e'


def engine(b):
    assert sha(b)==PAGE
    s=b.decode()
    a=s.index('      live.add(s);')
    z=s.index('    }finally{busy=false;saveMs',a)
    handle=s[a:z]
    s=s[:a]+"""      return materialize(s,signature,need[0]+need[1]);
"""+s[z:]
    handle=replace(handle,'return Object.freeze({size,history,n,signature,meta:tokens.byteLength+64,stored:need[0]+need[1],',
       '''const api=Object.freeze({size,history,n,signature,meta:tokens.byteLength+64,stored,spill,''')
    handle=replace(handle,'s.views=null;', 'handles.delete(api);s.views=null;')
    insert="""  const handles=new WeakMap();
  function materialize(s,signature,stored){
    const {n,size,history,tokens}=s;
"""+handle+"""
    function spill(directory,maxTokens,open){
      assert(!busy&&live.has(s)&&active===s);
      const anchors=[...live];
      const idle=()=>{
        checkState();
        assert(!busy&&live.size===anchors.length&&anchors.every(x=>live.has(x)),
          'Drop the active job before switching');
      };
      const source=item=>{
        const image=handles.get(item.snap);
        assert(!busy&&live.has(image)&&!anchors.includes(image)&&live.has(s));
        check(image,item.ids,item.ticket);
        return image;
      };
      return shelfFile({parent:s,directory,materialize,source,idle,specs:model.layerSpecs,validate,
                        maxTokens,open});
    }
    handles.set(api,s);
    return api;
  }
"""
    s=replace(s,'  return Object.freeze({capture,stats,resident});',insert+'  return Object.freeze({capture,stats,resident});')
    return s.encode()+b'\n'+(HERE/'spill.mjs').read_bytes()


def inject(s):
    s=replace(s,'  function hostBytes(){',"""  await restore(common,true);
  const local=common.snap.spill(out);
  function count(event,extra={}){
    log(event,{...extra,files:local.stats(),io:local.usage(),pages:shelf(),process:process.memoryUsage(),...mem()});
  }
  count('budget');
  function hostBytes(){""")
    s=replace(s,'      const entry=entries.get(job)??common;',"""      assert(!entries.size);
      const entry=local.load(job)??common;
      if(entry!==common)entries.set(job,entry);""")
    s=replace(s,'        entries.set(job,z);',"""        entries.clear();
        stored.append=local.add(job,z);
        z.snap.destroy();""")
    s=replace(s,'    }else assert(!handoff);',"""    }else{
      assert(!handoff);
      entries.get(job)?.snap.destroy();
      entries.clear();
    }
    assert(!entries.size&&shelf().retained.slots===2);""")
    s=replace(s,'results,stored,lesson,library','files:local.stats(),results,stored,lesson,library')
    # Independent physical replay of one lesson, with no disk-backed state available to the replay.
    s=replace(s,'    const recovery=await book.recover(', """    const oldest=Object.keys(jobs).filter(j=>cases.some(q=>q.job===j)).sort()[0];
    const current=local.load(oldest);
    assert(current);
    entries.set(oldest,current);
    count('oneReady',{job:oldest,history:current.snap.signature});
    // recover() deletes the ready image first, then rebuilds from the portable lesson alone.
    const recovery=await book.recover(""")
    s=replace(s,'    entries.clear();\n    await restore(root,true);',"""    entries.clear();
    local.drop(oldest);
    assert.equal(local.load(oldest),null);
    count('dropped',{job:oldest});
    await restore(root,true);""")
    s=replace(s,'    await session.close();root.snap.destroy();common.snap.destroy();',
        """    await session.close();
    local.close();
    count('unlinked');
    root.snap.destroy();common.snap.destroy();""")
    return s


if __name__=='__main__':
    (Path(sys.argv[1])).open('xb').write(engine((HERE.parent/'branch/pages.mjs').read_bytes()))
