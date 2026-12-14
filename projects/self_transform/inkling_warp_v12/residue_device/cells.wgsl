// All storage conversion uses integer words. The device never performs any
// floating point arithmetic on tiny or subnormal tag spellings.
const invalid_n = 16777216;
const count_special = 13184u;

fn fine_slot(j: u32) -> i32 {
    var p = 8u;
    for (var t = 0u; t < 5u; t++) {
        if (j <= (1u << (p+1u)) - 128u*(p-5u)) { break; }
        p++;
    }
    let b = 1u << p;
    let t = j - (b - 128u*(p-6u));
    return i32(b + t + (t-1u)/((1u << (p-7u))-1u));
}

fn small_floor(b: u32) -> u32 {
    if (b < 12416u) { return 0u; }
    return (128u + (b&127u)) >> (104u - (b>>7u));
}

fn special_word(k: i32) -> u32 {
    let a = u32(abs(k));
    if (a<=256u || a>14174u) { return 0u; }
    let p = firstLeadingBit(a);
    let d = 1u << (p-7u);
    if ((a&(d-1u))==0u) { return 0u; }
    let j = a - 128u*(p-7u) - a/d;
    let neg = u32(k < 0);
    if (neg==1u && j==1u) { return 0x80000000u; }
    if (j-neg>count_special) { return 0u; }
    let rank = count_special+1u-(j-neg);
    var lo = 1u;
    var hi = 13311u;
    for (var i=0u; i<14u; i++) {
        if (lo>=hi) { break; }
        let mid=(lo+hi)>>1u;
        if (mid-small_floor(mid)<rank) { lo=mid+1u; } else { hi=mid; }
    }
    return (lo<<16u)|(neg<<31u);
}

fn split_word(word: u32) -> vec2i {
    if (word==0u) { return vec2i(0); }
    let mag=word&0x7fffffffu;
    let expfield=mag>>23u;
    let sig=(mag&8388607u)|8388608u;
    let neg=word>>31u;
    let sign=1-2*i32(neg);
    let bad=vec2i(invalid_n,0);
    if (expfield>=128u) { return bad; }
    if (expfield>=104u) {
        let shift=127u-expfield;
        let v=sig>>shift;
        if ((v<<shift)==sig) { return vec2i(sign*i32(v),0); }
    }
    if (expfield>=121u) { return bad; }
    var k=0;
    if (expfield>=97u) {
        let shift=120u-expfield;
        let f=sig>>shift;
        if ((f<<shift)==sig) {
            k=sign*i32(f);
            if (special_word(k)!=0u) { return bad; }
        }
    }
    if (k==0) {
        let b=mag>>16u;
        if ((word&65535u)!=0u || b>=13312u) { return bad; }
        let rank=b-small_floor(b);
        let j=select(neg+count_special+1u-rank,1u,b==0u);
        k=sign*fine_slot(j);
    }
    // Arithmetic right shift floors negative half-ties consistently.
    let n=(k+64)>>7u;
    return vec2i(n,k-128*n);
}

fn fits(n: i32, r: i32) -> bool {
    if (abs(n)>=invalid_n) { return false; }
    if (r==0) { return true; }
    if (abs(n)>131072) { return false; }
    return abs(128*n+r)<invalid_n;
}

fn join_word(n: i32,r: i32) -> u32 {
    if (n==0 && r==0) { return 0u; }
    var k=n;
    var bias=104u;
    if (r!=0) {
        k=128*n+r;
        let word=special_word(k);
        if (word!=0u) { return word; }
        bias=97u;
    }
    let mag=u32(abs(k));
    let high=firstLeadingBit(mag);
    let mantissa=(mag<<(23u-high))&8388607u;
    return (u32(k<0)<<31u)|((bias+high)<<23u)|mantissa;
}
