/* Finite alphabet and monotone cells. d is computed in FP32, round to
 * nearest even without contraction. No ambient flush-to-zero. */
#ifndef IW12_PAIR_SOURCE_H
#define IW12_PAIR_SOURCE_H
#include "../float_merge/recovery.h"
#include <stddef.h>

#define LAST 0x3f80u
#define WORDS (2*(LAST+1u))
#define BF 1
#define HALF 2
#define COLS 3072

#if !defined(__FLT16_MANT_DIG__) || __FLT16_MANT_DIG__ != 11
#error "IEEE binary16 conversion required"
#endif
_Static_assert(sizeof(_Float16)==2,"binary16");

static inline uint16_t rounded(float v,int format) {
    if(format==BF) return (uint16_t)(bits(snap(v))>>16);
    _Float16 h=(_Float16)v;
    uint16_t out;
    memcpy(&out,&h,2);
    return out;
}

static inline float expand(uint16_t z,int format) {
    if(format==BF) return value((uint32_t)z<<16);
    _Float16 h;
    memcpy(&h,&z,2);
    return (float)h;
}

static inline uint16_t source(unsigned i) {
    return (uint16_t)(i>LAST ? i-LAST-1u : (0x8000u+LAST)-i);
}

static inline unsigned location(uint16_t z) {
    return z>=0x8000u ? (0x8000u+LAST)-z : LAST+1u+z;
}

static inline unsigned order(uint16_t z) {
    return z>=0x8000u ? (65535u-z) : (32768u+z);
}

static inline uint16_t ordinary(uint16_t x,float d,int format) {
    float w=expand(x,BF);
    return rounded(d==0.0f?w:w+d,format);
}

static inline unsigned outkey(unsigned i,float d,int format) {
    return order(ordinary(source(i),d,format));
}

static inline unsigned lower(unsigned k,float d,int format) {
    unsigned a=0,b=WORDS;
    while(a<b) {
        unsigned c=(a+b)/2;
        if(outkey(c,d,format)<k) a=c+1;
        else b=c;
    }
    return a;
}

typedef struct {
    uint16_t first,n;
    uint8_t donor;
} Region;

static inline Region exact_cell(uint16_t y,float d,int format) {
    unsigned k=order(y);
    unsigned left=lower(k&~1u,d,format);
    unsigned end=lower((k|1u)+1u,d,format);
    if(end-left==1u) return (Region){(uint16_t)left,1,1};
    unsigned center=lower(k|1u,d,format);
    if(k&1u)left=center;
    else end=center;
    return (Region){(uint16_t)left,(uint16_t)(end-left),0};
}

/* An approximate source is only a hint. Monotonicity certifies it if its
 * two neighbors fall outside the cell, or if the observed non-donor has
 * no second preimage. Otherwise take the exact three boundary searches. */
static inline Region cell(uint16_t y,float d,int format) {
    unsigned k=order(y);
    float v=expand(y,format);
    uint16_t g=rounded(d==0.0f?v:v-d,BF);
    if((g&0x7fffu)<=LAST){
        unsigned p=location(g);
        unsigned h=outkey(p,d,format);
        if(((h^k)>>1)==0){
            unsigned l=p ? outkey(p-1,d,format) : 0;
            unsigned r=p+1<WORDS ? outkey(p+1,d,format) : 65536u;
            if(((l^k)>>1)&&((r^k)>>1))return (Region){(uint16_t)p,1,1};
            if(h==k&&k!=l&&k!=r)return (Region){(uint16_t)p,1,0};
        }
    }
    return exact_cell(y,d,format);
}

static inline unsigned width(unsigned n) {
    return n<=1u?0u:(32u-__builtin_clz(n-1u));
}

typedef struct {
    uint8_t data[(15u*COLS+7u)/8u];
    uint16_t carrier[COLS];
    Region region[COLS];
    unsigned used,free,entries,worst;
} Record;

static inline void reset(Record *s) {
    s->used=s->free=s->entries=s->worst=0;
}

static inline void put(Record *s,unsigned p,unsigned b) {
    for(unsigned j=0;j<b;j++){
        if(!(s->used&7u))s->data[s->used>>3]=0;
        s->data[s->used>>3]|=(uint8_t)(((p>>j)&1u)<<(s->used&7u));
        s->used++;
    }
}

static inline unsigned get(const Record *s,unsigned *cursor,unsigned b) {
    unsigned v=0;
    for(unsigned j=0;j<b;j++,(*cursor)++)
        v|=((s->data[*cursor>>3]>>(*cursor&7u))&1u)<<j;
    return v;
}

/* Emits the conventional words and their side stream. */
static inline bool prepare(const uint16_t *x,const float *d,int format,
                           unsigned n,uint16_t *y,Record *s) {
    reset(s);
    for(unsigned i=0;i<n;i++){
        if((x[i]&0x7fffu)>LAST||!shift_word(d[i]))return false;
        y[i]=ordinary(x[i],d[i],format);
        Region v=cell(y[i],d[i],format);
        unsigned p=location(x[i])-v.first;
        if(p>=v.n)return false;
        if(v.donor)s->carrier[s->free++]=(uint16_t)i;
        else if(v.n>1){
            put(s,p,width(v.n));
            s->entries++;
            if(v.n>s->worst)s->worst=v.n;
        }
    }
    return true;
}

static inline bool embed(uint16_t *y,const Record *s) {
    if(s->used>s->free)return false;
    for(unsigned j=0;j<s->used;j++){
        unsigned k=s->carrier[j];
        y[k]=(uint16_t)((y[k]&~1u)|((s->data[j>>3]>>(j&7u))&1u));
    }
    return true;
}

/* side == NULL means all recovery information must be in y. The only
 * contents of scratch read are written by this invocation. */
static inline bool decode(const uint16_t *y,const float *d,int format,unsigned n,
                          uint16_t *x,Record *s,const Record *side) {
    reset(s);
    for(unsigned i=0;i<n;i++){
        if(!shift_word(d[i])||(y[i]&0x7fffu)>0x4000u)return false;
        Region v=cell(y[i],d[i],format);
        if(!v.n)return false;
        s->region[i]=v;
        if(v.donor)s->carrier[s->free++]=(uint16_t)i;
        else s->used+=width(v.n);
    }
    if(side){
        if(s->used!=side->used)return false;
    }else{
        unsigned need=s->used;
        if(need>s->free)return false;
        s->used=0;
        for(unsigned j=0;j<need;j++)put(s,y[s->carrier[j]]&1u,1);
        side=s;
    }
    unsigned cursor=0,donor=0;
    for(unsigned i=0;i<n;i++){
        Region v=s->region[i];
        unsigned index=get(side,&cursor,width(v.n));
        if(index>=v.n)return false;
        x[i]=source((unsigned)v.first+index);
        if(v.donor){
            bool used=side==s&&donor<s->used;
            if(!used&&ordinary(x[i],d[i],format)!=y[i])return false;
            donor++;
        }
    }
    return cursor==s->used;
}
#endif
