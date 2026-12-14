/* A bijection from promoted BF16 into a displacement-specific subset of FP32.
 * See PROOF.md. No fast math, contraction, FTZ or rounding-mode changes. */
#ifndef ST12_MERGE_F32_H
#define ST12_MERGE_F32_H
#include <float.h>
#include <fenv.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

_Static_assert(sizeof(float)==4 && FLT_RADIX==2 && FLT_MANT_DIG==24 &&
               FLT_MAX_EXP==128 && FLT_EVAL_METHOD==0,"IEEE binary32 required");

static inline uint32_t bits(float x) {
    uint32_t v;
    memcpy(&v,&x,sizeof(v));
    return v;
}

static inline float value(uint32_t v) {
    float x;
    memcpy(&x,&v,sizeof(x));
    return x;
}

static inline bool fp_ok(void) {
    /* A subnormal operand and a subnormal result are both necessary. */
    volatile float tiny=value(1), two=2.0f;
    return fegetround()==FE_TONEAREST && bits(tiny*two)==2u && bits(-0.0f)==0x80000000u;
}

static inline bool source_word(float x) {
    return !(bits(x)&65535u) && (bits(x)&0x7fffffffu)<=0x3f800000u;
}

static inline bool shift_word(float d) {
    return (bits(d)&0x7fffffffu)<=0x3f800000u;
}

static inline float snap(float x) {
    uint32_t w=bits(x);
    return value((w+32767u+((w>>16)&1u))&0xffff0000u);
}

typedef struct {
    float h,anchor;
    uint32_t cut;
} Scale;

static inline Scale scale_of(float d) {
    uint32_t e=(bits(d)>>23)&255u;
    if(e<63u)e=63u;
    float h=value((e-22u)<<23);
    return (Scale){h,nearbyintf(d/h)*h,(e-13u)<<7};
}

static inline bool encode_source(float x,float d,float *out) {
    if(!source_word(x)||!shift_word(d))return false;
    if(d==0.0f){ *out=x; return true; }
    float y=x+d;
    if(bits(snap(y-d))==bits(x)){ *out=y; return true; }
    Scale s=scale_of(d);
    uint32_t magnitude=(bits(x)>>16)&32767u;
    if(magnitude>=s.cut)return false;
    uint32_t k=514u+4u*(s.cut-1u-magnitude);
    *out=s.anchor+copysignf((float)k*s.h,x);
    return true;
}

static inline bool decode_source(float y,float d,float *out) {
    if(!shift_word(d)||(bits(y)&0x7fffffffu)>0x40000000u)return false;
    if(d==0.0f){ *out=y; return source_word(y); }
    float x=snap(y-d);
    if(source_word(x)&&bits(x+d)==bits(y)){ *out=x; return true; }
    Scale s=scale_of(d);
    float pos=(y-s.anchor)/s.h;
    float n=fabsf(pos);
    if(!(n>=514.0f&&n<65536.0f) || n!=truncf(n))return false;
    uint32_t code=(uint32_t)n-514u;
    if((code&3u)||(code>>2)>=s.cut)return false;
    x=value(((s.cut-1u-(code>>2))<<16)|(bits(pos)&0x80000000u));
    float check;
    if(!encode_source(x,d,&check)||bits(check)!=bits(y))return false;
    *out=x;
    return true;
}

#endif
