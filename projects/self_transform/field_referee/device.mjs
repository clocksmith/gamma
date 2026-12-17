// The calling module supplies the pinned v17 resident session and instrumentation.
import assert from 'node:assert/strict';
import {capture,historyDigest} from './chat_state.mjs';
import {key} from './rivals.mjs';

export function methods({gen,state,device,opts,pages,ready,fullReset,rewind,position,modelId,inputId}) {
  async function next(ids) {
    assert(ids.length && position()+ids.length<=1024);
    const row=await gen._prefillInputIdsToLogits(ids,{...opts});
    await ready();
    await pages.flush();
    assert(row instanceof Float32Array && row.length===200058);
    return row.slice();
  }
  async function snapshot(ids) {
    const ticket=key([modelId,inputId,ids]);
    assert.equal(position(),ids.length);
    const snap=capture(device,state,ids,ticket);
    await ready();
    return {
      size:snap.size,
      async restore(prefix,continuation) {
        assert(continuation.length>0);
        const link=key([modelId,inputId,prefix]);
        const full=prefix.concat(continuation);
        snap.identify(full,link);
        await rewind(0);
        const suffix=snap.restore(full,link);
        assert.deepEqual(suffix,continuation);
        await ready();
        await rewind(prefix.length);
      },
      destroy:snap.destroy
    };
  }
  return {next,snapshot,reset:fullReset,signature:()=>historyDigest(device,state,position())};
}
