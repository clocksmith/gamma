// Only the two answer rows are bound. Each invocation owns two half words.
@group(0) @binding(0) var<storage,read_write> yes:array<u32>;
@group(0) @binding(1) var<storage,read_write> no:array<u32>;
@group(0) @binding(2) var<storage,read> bits:array<u32>;
@compute @workgroup_size(64)
fn exchange(@builtin(global_invocation_id) i:vec3u) {
  let j=i.x;
  let b=(bits[j>>4u]>>((j&15u)*2u))&3u;
  let mask=select(0u,65535u,(b&1u)!=0u)|select(0u,0xffff0000u,(b&2u)!=0u);
  let xor=(yes[j]^no[j])&mask;
  yes[j]^=xor;
  no[j]^=xor;
}
