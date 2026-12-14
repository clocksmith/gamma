// Each invocation owns an four-word orbit throughout the two passes.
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
    return base + 384u*(i/2u) + 128u*(i%2u);
}

fn run(j: u32, write_mode: bool) {
    let row = j/512u;
    let origin = row*3072u;
    if (origin >= arrayLength(&weights)) { return; }
    let first = 2u*((j%512u)/128u);
    let coord = j%128u;
    let base = first*384u + coord;
    var valid = 0u;
    var q: array<i32,4>;
    for (var k=0u; k<4u; k++) {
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
        let begin = 1u + 337u*z;
        let flags = cmd[begin];
        let mode = flags&15u;
        let axis = (flags>>4u)&3u;
        let inv = (flags&256u)!=0u;
        let shift = (flags>>12u)&7u;
        // The same sign bit and the same per-24-row magnitude as the packet.
        let bit = (cmd[begin+1u+row/32u]>>(row%32u))&1u;
        let magrow = code_byte(begin+1u,288u+row/24u);
        let r = select(magrow,-magrow,bit==1u)*i32(1u<<shift);
        for (var p=0u; p<2u; p++) {
            let i = 2u*p;
            let k = 2u*(p^axis)+1u;
            let both = (1u<<i)|(1u<<k);
            if ((valid&both)!=both) { continue; }
            let band = 24u*(first+p)+(24u*coord)/128u;
            let pos = 384u+5u*band;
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
    for (var i=0u; i<4u; i++) {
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
