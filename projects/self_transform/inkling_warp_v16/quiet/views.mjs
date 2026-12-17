// One serialized owner, one private model. Invalidate before attempting a write.
// No command strings participate in the decision. A failed operation stays dirty.
import assert from 'node:assert/strict';

export function track(io,inspect=false){
  const output={...io};
  let witness=null,active=false;
  let writes=0,checked=0,kept=0;
  for(const key of ['reset','push','choose','probe','restore']){
    assert.equal(typeof io[key],'function');
    output[key]=async(...args)=>{
      assert(!active,'Overlapping history changes');
      active=true;witness=null;writes++;
      try{
        const value=await io[key](...args);
        if(key==='restore'&&args[1]===true){
          const item=args[0];
          assert(item?.snap?.signature);
          witness={item,snap:item.snap,signature:item.snap.signature};
          checked++;
        }
        return value;
      }finally{active=false;}
    };
  }
  async function settle(item){
    assert(!active);
    if(witness===null||witness.item!==item||witness.snap!==item.snap||
      witness.signature!==item.snap.signature){
      await output.restore(item,true);
      return {restored:true,checked,kept,writes};
    }
    if(inspect){
      const expected=witness.signature;
      active=true;
      const saved=witness;witness=null;
      try{
        assert.equal(await io.signature(),expected);
        witness=saved;
      }finally{active=false;}
    }
    kept++;
    return {restored:false,checked,kept,writes};
  }
  return {device:output,settle};
}
