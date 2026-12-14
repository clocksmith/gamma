// Each invocation owns an eight-word orbit throughout the two passes.
// The CPU dispatches preflight on all sites before the first commit.
@group(0) @binding(0) var<storage,read_write> weights: array<u32>;
@group(0) @binding(1) var<storage,read> cmd: array<u32>;
@group(0) @binding(2) var<storage,read> lut: array<i32>;
@group(0) @binding(3) var<storage,read_write> problem: atomic<u32>;

fn code_byte(p: u32, j: u32) -> i32 {
    let v = (cmd[p + j/4u] >> ((j%4u)*8u)) & 255u;
    return i32(v^128u)-128;
}

// a*x = 16384*a*floor(x/16384) + a*rem. Neither product overflows i32.
fn mul14(x: i32, a: i32) -> i32 {
    let neg = (x^a)>>31u;
    return (x>>14u)*a + (((x & 16383)*a + 8192 + neg)>>14u);
}

fn bend(x: i32, gain: i32) -> i32 {
    let k = u32((x+512)>>10u)&1023u;
    let y = lut[k]*gain;
    return (y + 32 + (y>>31u))>>6u;
}

fn col(base: u32, i: u32) -> u32 {
    return base + (i&1u) + ((i&6u)<<5u);
}

fn run(j: u32, write_mode: bool) {
    let origin = j/384u * 3072u;
    if (origin >= arrayLength(&weights)) { return; }
    let group_index = j%384u;
    let base = (group_index/32u)*256u + (group_index%32u)*2u;
    var valid = 0u;
    var q: array<i32,8>;
    for (var k=0u; k<8u; k++) {
        let word = weights[origin+col(base,k)];
        let mag = word&0x7fffffffu;
        if (mag >= 0x7f800000u) {
            if (!write_mode) { atomicOr(&problem,2u); }
            return;
        }
        // Word-level test rejects negative zero and all nonzero subnormals.
        if ((word!=0u && mag<0x34000000u) || mag>=0x40000000u) { continue; }
        let x = bitcast<f32>(word)*8388608.0;
        if (f32(i32(x)) != x) { continue; }
        q[k]=i32(x);
        valid |= (1u<<k);
    }
    for (var z=0u; z<cmd[0]; z++) {
        let begin = 1u + 2497u*z;
        let flags = cmd[begin];
        let mode = flags&15u;
        let axis = (flags>>4u)&3u;
        let inv = (flags&256u)!=0u;
        let shift = (flags>>12u)&7u;
        let r = code_byte(begin+1u,j/384u)*i32(1u<<shift);
        let mask = 1u<<axis;
        let stride = select(select(128u,64u,axis==1u),1u,axis==0u);
        for (var p=0u; p<4u; p++) {
            let i = (p&(mask-1u)) | ((p&(~(mask-1u)))<<1u);
            let k = i|mask;
            let both = (1u<<i)|(1u<<k);
            if ((valid&both)!=both) { continue; }
            let low = col(base,i);
            let plane = (low&(stride-1u)) + ((low>>1u)&(~(stride-1u)));
            let pos = 2304u + 5u*plane;
            let t = code_byte(begin+1u,pos);
            let g = code_byte(begin+1u,pos+1u);
            let h = code_byte(begin+1u,pos+2u);
            let dx = code_byte(begin+1u,pos+3u)*r;
            let dy = code_byte(begin+1u,pos+4u)*r;
            let a = t*16;
            let b = select(lut[1152+t],g*16,mode==4u);
            let c = select(a,h*16,mode==4u);
            let linear = mode==1u || mode==3u || mode==4u;
            let harmonic = mode==2u || mode==3u;
            var x = q[i];
            var y = q[k];
            if (!inv) {
                if (linear) {
                    x-=mul14(y,a);
                    y+=mul14(x,b);
                    x-=mul14(y,c);
                }
                if (harmonic) {
                    x+=bend(y,g);
                    y+=bend(x,h);
                }
                x+=dx;
                y+=dy;
            } else {
                x-=dx;
                y-=dy;
                if (harmonic) {
                    y-=bend(x,h);
                    x-=bend(y,g);
                }
                if (linear) {
                    x+=mul14(y,c);
                    y-=mul14(x,b);
                    x+=mul14(y,a);
                }
            }
            if ((abs(x)>=16777216 || abs(y)>=16777216)) {
                if (!write_mode) { atomicOr(&problem,1u); }
                return;
            }
            q[i]=x;
            q[k]=y;
        }
    }
    if (!write_mode) { return; }
    for (var i=0u; i<8u; i++) {
        if ((valid&(1u<<i))!=0u) {
            weights[origin+col(base,i)]=bitcast<u32>(f32(q[i])*(1.0/8388608.0));
        }
    }
}

@compute @workgroup_size(64)
fn preflight(@builtin(global_invocation_id) id: vec3u) {
    run(id.x,false);
}

@compute @workgroup_size(64)
fn commit(@builtin(global_invocation_id) id: vec3u) {
    if (atomicLoad(&problem)==0u) { run(id.x,true); }
}
