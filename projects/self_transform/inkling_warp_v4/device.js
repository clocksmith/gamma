async function move(packet,sign,label){
  guard();
  const start=tick(),{keys,gain,a,b,kind}=unpack(packet,pin);
  const aa=embedding(a),bb=embedding(b);
  const order=sign>0?[23,22]:[22,23];
  const c={};
  for(const l of order){
    const buf=new Float32Array(H+W);
    buf.set(normalized(aa.map((x,k)=>((x-bb[k])*gamma[k]*(1+conv[l][k*4+3]))/Math.sqrt(5))));
    buf.set(keys[l-22],H);c[l]=op.storage(buf);
  }
  for(const commit of [false,true])for(const l of order)
    await op.dispatch(state[l],c[l],gain,sign,commit,kind);
  for(const l of order)c[l].destroy();
  guard();
  const ms=tick()-start,hashes=await digest();
  log({type:'move',kind,label,sign,order,ms,verifiedMs:tick()-start,hashes});
  return hashes;
}
const stop=()=>{
  for(const l of layers){state[l].codes.destroy();state[l].scales.destroy();keyBuffers[l].destroy()}
  op.close();guard();log({type:'done',end:check(),peakKiB:process.resourceUsage().maxRSS});
};
