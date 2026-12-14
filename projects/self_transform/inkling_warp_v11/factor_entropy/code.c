/* Adaptive arithmetic coding for bit-exact FP32/BF16 factor arrays.
 * Only the declared arrays are encoded. No stream contains executable code.
 * Exact 32-bit intervals. Every symbol count starts at one.
 */
#include <stdint.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>

#define HALF (UINT32_C(1)<<31)
#define QUARTER (UINT32_C(1)<<30)
#define ECOUNT 40000
typedef struct {
    uint32_t lo, hi, v;
    uint8_t *bytes;
    size_t cap, bits, waiting;
    int read, invalid;
} Cursor;
typedef struct { uint32_t nodes[ECOUNT]; } Model;

static inline uint32_t digit(Cursor *c,uint32_t d) {
    if ((c->bits>>3)>=c->cap){c->invalid=1;return 0;}
    uint8_t *p=c->bytes+(c->bits>>3);
    uint32_t k=(uint32_t)(7-(c->bits++&7));
    if (c->read) return (*p>>k)&1;
    if (k==7)*p=0;
    *p|=(uint8_t)(d<<k);
    return 0;
}
static inline void flush(Cursor *c,uint32_t b) {
    digit(c,b);
    while(c->waiting){digit(c,b^1);--c->waiting;}
}
static inline void normalize(Cursor *c) {
    for(;;){
        uint32_t offset=0;
        if(c->hi<HALF){if(!c->read)flush(c,0);}
        else if(c->lo>=HALF){
            if(!c->read)flush(c,1);
            offset=HALF;
        }else if(c->lo>=QUARTER&&c->hi<HALF+QUARTER){
            if(!c->read)++c->waiting;
            offset=QUARTER;
        }else break;
        c->lo=(c->lo-offset)<<1;
        c->hi=((c->hi-offset)<<1)|1;
        if(c->read)c->v=((c->v-offset)<<1)|digit(c,0);
    }
}
static inline uint32_t symbol(Cursor *c,uint32_t *tree,uint32_t n,uint32_t x){
    /* n is a power of two. Fenwick tree stores increments over unit masses. */
    uint32_t total=n+(tree?tree[n-1]:0);
    uint64_t w=(uint64_t)c->hi-c->lo+1;
    uint32_t a=0,b;
    if(c->read){
        uint32_t u=(uint32_t)((((uint64_t)c->v-c->lo+1)*total-1)/w);
        x=0;
        if(!tree)x=u;
        else for(uint32_t k=n>>1;k;k>>=1){
            uint32_t t=x+k;
            uint32_t d=k+tree[t-1];
            if(a+d<=u){x=t;a+=d;}
        }
    }else if(tree){
        for(uint32_t i=x;i;i-=i&-i)a+=tree[i-1];
        a+=x;
    }
    if(!tree)a=x;
    b=x+1;
    if(tree){
        for(uint32_t i=x+1;i;i-=i&-i)b+=tree[i-1];
        for(uint32_t i=x+1;i<=n;i+=i&-i)++tree[i-1];
    }
    c->hi=c->lo+(uint32_t)((w*b)/total)-1;
    c->lo=c->lo+(uint32_t)((w*a)/total);
    normalize(c);
    return x;
}
static inline uint32_t pair_bytes(Cursor *c,uint32_t *h,uint32_t x) {
    uint32_t a=symbol(c,h,256,x>>8);
    return (a<<8)|symbol(c,h+256,256,x&255);
}
static inline uint32_t field(Cursor *c,uint32_t *h,uint32_t k,uint32_t x){
    if(k==0||k==9)return pair_bytes(c,h,x);
    if(k==8)return symbol(c,0,65536,x);
    if(k==10){
        uint32_t a=symbol(c,h,256,x>>8);
        return (a<<8)|symbol(c,h+256+256*(a==0),256,x&255);
    }
    uint32_t e=(x>>7)&255,m=x&127,a;
    if(k==1)a=symbol(c,h,32768,x&32767);
    else {
        e=symbol(c,h,256,e);
        if(k==2)m=symbol(c,h+256,128,m);
        else if(k==3)m=symbol(c,h+256+(e<<7),128,m);
        else if(k==4||k==5){
            uint32_t y=0;
            uint32_t *base=h+256+(k==5?e*14:0);
            for(int j=6;j>=0;--j)y=(y<<1)|symbol(c,base+2*j,2,(m>>j)&1);
            m=y;
        }else{
            /* Exponent-specific law for the top four bits. For remaining
             * bits share a law across exponents, conditional on those four. */
            uint32_t g=symbol(c,h+256+e*16,16,m>>3);
            uint32_t t=symbol(c,h+256+4096+8*g,8,m&7);
            m=8*g+t;
        }
        a=(e<<7)|m;
    }
    return a|(symbol(c,h+35000+2*(a==0),2,x>>15)<<15);
}

int factor_channel(uint16_t *values, size_t n, const uint32_t *lengths,
                   size_t parts, unsigned int kind, int grouping, int recover,
                   uint8_t *stream, size_t cap, size_t *size){
    if(!values||!lengths||!stream||!size||!cap||!n||n>50000000||parts<2||
       parts>1024||parts%2||grouping<0||grouping>2||recover<0||recover>1||
       (kind>6&&(kind<8||kind>10)))return 1;
    size_t i=0;
    for(size_t p=0;p<parts;p++){
        if(!lengths[p]||lengths[p]>n-i)return 1;
        i+=lengths[p];
    }
    if(i!=n)return 1;
    Model *state=calloc(2,sizeof(*state));
    if(!state)return 2;
    Cursor c={.lo=0,.hi=UINT32_MAX,.read=recover,.bytes=stream,.cap=cap};
    if(recover)for(int k=0;k<32;k++)c.v=(c.v<<1)|digit(&c,0);
    i=0;
    for(size_t p=0;p<parts;++p){
        Model *model=state+(grouping==1?(p&1):0);
        if(grouping==2)memset(model,0,sizeof(*model));
        size_t end=i+lengths[p];
        for(;i<end;i++){
            uint32_t v=field(&c,model->nodes,kind,recover?0:values[i]);
            if(c.invalid){free(state);return 3;}
            if(recover)values[i]=(uint16_t)v;
        }
    }
    if(!recover){
        c.waiting++;
        flush(&c,c.lo>=QUARTER);
        for(int k=0;k<32;k++)digit(&c,0);
    }
    *size=(c.bits+7)/8;
    free(state);
    return c.invalid?3:0;
}
